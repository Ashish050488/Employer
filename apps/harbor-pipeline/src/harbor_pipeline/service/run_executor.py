"""Execute a run's step plan as pipeline CLI subprocesses, streaming output line by line."""

from __future__ import annotations

import asyncio
import re
import time
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from ..config import PIPELINE_ROOT
from .process_tree import start_pipeline_process, terminate_process_tree
from .run_event_channel import RunEventChannel
from .run_models import RunRecord, RunStatus, RunStep, build_step_plan
from .run_output_parser import extract_output_summary
from .settings import ServiceSettings

PROGRESS_LINE_PATTERN = re.compile(r"^\[progress\]\s+(\d+)\s*/\s*(\d+)\s*(.*)$")
STDOUT_TAIL_LINE_COUNT = 2000
ProgressCallback = Callable[[bool], Awaitable[None]]


@dataclass
class RunExecution:
    """Mutable handle shared between the worker executing a run and cancel requests."""

    run_id: str
    process: asyncio.subprocess.Process | None = None
    is_cancel_requested: bool = False
    terminated_process_ids: set[int] = field(default_factory=set)

    async def request_cancel(self) -> None:
        self.is_cancel_requested = True
        await self.terminate_current_process()

    async def terminate_current_process(self) -> None:
        process = self.process
        if process is not None and process.returncode is None and process.pid not in self.terminated_process_ids:
            self.terminated_process_ids.add(process.pid)
            await asyncio.to_thread(terminate_process_tree, process.pid)


@dataclass
class ExecutionOutcome:
    status: str
    result_summary: dict[str, Any]


@dataclass
class _StepResult:
    exit_code: int | None
    duration_milliseconds: int
    stdout_tail: deque[str]
    has_timed_out: bool = False


class RunExecutor:
    def __init__(self, settings: ServiceSettings) -> None:
        self.settings = settings
        self.pipeline_command = settings.build_pipeline_command()

    async def execute(
        self, run: RunRecord, execution: RunExecution, channel: RunEventChannel, report_progress: ProgressCallback
    ) -> ExecutionOutcome:
        steps = build_step_plan(run.kind, run.parameters)
        run.total_steps = len(steps)
        deadline = time.monotonic() + self.settings.run_timeout_seconds
        step_summaries: list[dict[str, Any]] = []
        for step_index, step in enumerate(steps):
            if execution.is_cancel_requested:
                break
            run.completed_steps, run.current_step = step_index, step.name
            await report_progress(True)
            channel.publish("log", {"line": "$ harbor-pipeline " + " ".join(step.arguments), "stream": "system",
                                    "step": step.name})
            step_result = await self._execute_step(step, len(steps), run, execution, channel, report_progress, deadline)
            step_summaries.append({"name": step.name, "exitCode": step_result.exit_code,
                                   "durationMs": step_result.duration_milliseconds})
            base_summary = {"exitCode": step_result.exit_code, "steps": step_summaries}
            if execution.is_cancel_requested:
                break
            if step_result.has_timed_out:
                return ExecutionOutcome(RunStatus.FAILED, {**base_summary, "failedStep": step.name,
                                        "errorCode": "RUN_TIMED_OUT", "errorMessage": "The run exceeded its time limit."})
            if step_result.exit_code != 0:
                return ExecutionOutcome(RunStatus.FAILED, {**base_summary, "failedStep": step.name,
                                        "errorCode": "STEP_FAILED",
                                        "errorMessage": f"Step '{step.name}' exited with code {step_result.exit_code}."})
            if step_index == len(steps) - 1:
                run.completed_steps, run.current_step = run.total_steps, None
                await report_progress(True)
                return ExecutionOutcome(RunStatus.SUCCEEDED, {
                    **base_summary, "output": extract_output_summary(step_result.stdout_tail)})
        return ExecutionOutcome(RunStatus.CANCELLED, {"exitCode": None, "steps": step_summaries,
                                "errorCode": "RUN_CANCELLED", "errorMessage": "The run was cancelled."})

    async def _execute_step(
        self,
        step: RunStep,
        step_count: int,
        run: RunRecord,
        execution: RunExecution,
        channel: RunEventChannel,
        report_progress: ProgressCallback,
        deadline: float,
    ) -> _StepResult:
        started_at = time.monotonic()
        stdout_tail: deque[str] = deque(maxlen=STDOUT_TAIL_LINE_COUNT)
        process = await start_pipeline_process(
            [*self.pipeline_command, *step.arguments], PIPELINE_ROOT, self.settings.build_pipeline_environment()
        )
        execution.process = process
        if execution.is_cancel_requested:
            await execution.terminate_current_process()

        async def pump_stream(stream: asyncio.StreamReader, stream_name: str) -> None:
            while True:
                try:
                    raw_line = await stream.readline()
                except (ValueError, asyncio.LimitOverrunError):
                    raw_line = await stream.read(self.settings.maximum_log_line_characters)
                if not raw_line:
                    return
                line = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
                if len(line) > self.settings.maximum_log_line_characters:
                    line = line[: self.settings.maximum_log_line_characters] + " [truncated]"
                if stream_name == "stdout":
                    stdout_tail.append(line)
                channel.publish("log", {"line": line, "stream": stream_name, "step": step.name})
                progress_match = PROGRESS_LINE_PATTERN.match(line)
                if progress_match:
                    _apply_progress_line(run, step, step_count, progress_match)
                    await report_progress(False)

        has_timed_out = False
        pump_tasks = asyncio.gather(pump_stream(process.stdout, "stdout"), pump_stream(process.stderr, "stderr"))
        try:
            await asyncio.wait_for(asyncio.shield(pump_tasks), timeout=max(0.0, deadline - time.monotonic()))
        except TimeoutError:
            has_timed_out = True
            await execution.terminate_current_process()
            await pump_tasks
        except asyncio.CancelledError:
            await asyncio.shield(execution.terminate_current_process())
            pump_tasks.cancel()
            raise
        exit_code = await process.wait()
        duration_milliseconds = int((time.monotonic() - started_at) * 1000)
        return _StepResult(exit_code, duration_milliseconds, stdout_tail, has_timed_out)


def _apply_progress_line(run: RunRecord, step: RunStep, step_count: int, progress_match: re.Match[str]) -> None:
    completed_count, total_count, label = int(progress_match[1]), int(progress_match[2]), progress_match[3].strip()
    if step_count == 1 and total_count > 0:
        run.completed_steps = min(completed_count, total_count)
        run.total_steps = total_count
        run.current_step = label or step.name
    else:
        run.current_step = f"{step.name} ({completed_count}/{total_count}{' ' + label if label else ''})"
