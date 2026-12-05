"""Start pipeline subprocesses in their own process group and terminate whole process trees."""

from __future__ import annotations

import asyncio
import logging
import subprocess
import sys
from pathlib import Path

import psutil

logger = logging.getLogger("harbor_pipeline.service.process")

STREAM_READ_LIMIT_BYTES = 4 * 1024 * 1024
TERMINATE_GRACE_SECONDS = 5.0


async def start_pipeline_process(
    command: list[str], working_directory: Path, environment: dict[str, str]
) -> asyncio.subprocess.Process:
    platform_options: dict[str, object] = (
        {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
        if sys.platform == "win32"
        else {"start_new_session": True}
    )
    return await asyncio.create_subprocess_exec(
        *command,
        cwd=str(working_directory),
        env=environment,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        limit=STREAM_READ_LIMIT_BYTES,
        **platform_options,
    )


def terminate_process_tree(root_process_id: int, grace_seconds: float = TERMINATE_GRACE_SECONDS) -> int:
    """Terminate the process and all its descendants; kill stragglers. Returns how many were signalled."""
    try:
        root_process = psutil.Process(root_process_id)
        descendant_processes = root_process.children(recursive=True)
    except psutil.NoSuchProcess:
        return 0
    target_processes = [*descendant_processes, root_process]
    for target_process in target_processes:
        try:
            target_process.terminate()
        except psutil.NoSuchProcess:
            continue
        except psutil.AccessDenied:
            logger.warning("access denied terminating process", extra={"processId": target_process.pid})
    _gone_processes, surviving_processes = psutil.wait_procs(target_processes, timeout=grace_seconds)
    for surviving_process in surviving_processes:
        try:
            surviving_process.kill()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return len(target_processes)
