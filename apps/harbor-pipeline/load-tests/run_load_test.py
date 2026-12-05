"""Run the Locust scenario headless against a freshly started service, one stage per user count.

For every stage this script starts ``python -m harbor_pipeline.service`` with production settings
(single uvicorn worker, request logging on, bearer token, fake pipeline so the measurement is the
service and not click/Docker), samples the server's memory every second, runs Locust, reads the
peak SSE stream count from /health, stops the server with CTRL_BREAK (graceful) and writes
``results/<label>-<users>-users_*.csv`` plus ``results/<label>-summary.json``.

Usage: python load-tests/run_load_test.py --label baseline --users 100 250 500 --duration-seconds 150
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import signal
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import psutil

PIPELINE_ROOT = Path(__file__).resolve().parents[1]
LOAD_TEST_DIRECTORY = PIPELINE_ROOT / "load-tests"
RESULTS_DIRECTORY = LOAD_TEST_DIRECTORY / "results"
LOAD_DATA_DIRECTORY = PIPELINE_ROOT / "service-data" / "load-test"
API_TOKEN = "load-test-token"
SERVER_PORT = 8000
SPAWN_RATE_USERS_PER_SECOND = 50


def start_server(stage_label: str, extra_environment: dict[str, str]) -> subprocess.Popen:
    stage_data_directory = LOAD_DATA_DIRECTORY / f"stage-{stage_label}"
    environment = {
        **os.environ, "PYTHONPATH": str(PIPELINE_ROOT / "src"), "FACTORY_API_TOKEN": API_TOKEN,
        "FACTORY_PORT": str(SERVER_PORT), "FACTORY_USE_FAKE_PIPELINE": "true",
        "FACTORY_DATA_DIRECTORY": str(stage_data_directory),
        "FACTORY_TASKS_DIRECTORY": str(LOAD_DATA_DIRECTORY / "tasks"),
        "FACTORY_FAKE_PIPELINE_LINE_COUNT": "300", "FACTORY_FAKE_PIPELINE_LINE_DELAY_SECONDS": "0.2",
        **extra_environment,
    }
    stage_data_directory.mkdir(parents=True, exist_ok=True)
    server_log = open(stage_data_directory / "server.log", "wb")  # noqa: SIM115 - closed with the process
    server_process = subprocess.Popen(
        [sys.executable, "-m", "harbor_pipeline.service"], cwd=PIPELINE_ROOT, env=environment,
        stdout=server_log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
    )
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            fetch_health()
            return server_process
        except OSError:
            time.sleep(0.3)
    server_process.kill()
    raise RuntimeError("service did not become healthy")


def fetch_health() -> dict:
    with urllib.request.urlopen(f"http://127.0.0.1:{SERVER_PORT}/api/v1/health", timeout=5) as response:
        return json.loads(response.read())["data"]


def stop_server(server_process: subprocess.Popen) -> float:
    started_at = time.monotonic()
    server_process.send_signal(signal.CTRL_BREAK_EVENT)
    try:
        server_process.wait(timeout=30)
    except subprocess.TimeoutExpired:
        server_process.kill()
        server_process.wait()
    return round(time.monotonic() - started_at, 2)


def find_service_process(launcher_process_id: int) -> psutil.Process:
    """On Windows a venv python.exe is a launcher that re-executes the base interpreter as a child.

    The service is that child; pipeline subprocesses are its children and are not counted.
    """
    launcher_process = psutil.Process(launcher_process_id)
    child_processes = launcher_process.children(recursive=False)
    return child_processes[0] if child_processes else launcher_process


class MemorySampler(threading.Thread):
    def __init__(self, process_id: int) -> None:
        super().__init__(daemon=True)
        self.process = find_service_process(process_id)
        self.peak_rss_bytes = 0
        self.peak_cpu_percent = 0.0
        self.cpu_samples: list[float] = []
        self.should_stop = threading.Event()

    def run(self) -> None:
        self.process.cpu_percent(None)
        while not self.should_stop.wait(1.0):
            try:
                self.peak_rss_bytes = max(self.peak_rss_bytes, self.process.memory_info().rss)
                cpu_percent = self.process.cpu_percent(None)
            except psutil.NoSuchProcess:
                return
            self.cpu_samples.append(cpu_percent)
            self.peak_cpu_percent = max(self.peak_cpu_percent, cpu_percent)


def run_locust(csv_prefix: Path, user_count: int, duration_seconds: int) -> None:
    command = [
        sys.executable, "-m", "locust", "-f", str(LOAD_TEST_DIRECTORY / "locustfile.py"), "--headless",
        "--host", f"http://127.0.0.1:{SERVER_PORT}", "-u", str(user_count), "-r", str(SPAWN_RATE_USERS_PER_SECOND),
        "-t", f"{duration_seconds}s", "--stop-timeout", "5", "--csv", str(csv_prefix), "--only-summary",
        "--exit-code-on-error", "0", "--loglevel", "WARNING",
    ]
    subprocess.run(command, cwd=PIPELINE_ROOT, env={**os.environ, "FACTORY_API_TOKEN": API_TOKEN}, check=True)


def read_stats(csv_prefix: Path) -> list[dict]:
    with open(f"{csv_prefix}_stats.csv", encoding="utf-8") as stats_file:
        return list(csv.DictReader(stats_file))


def run_stage(label: str, user_count: int, duration_seconds: int, extra_environment: dict[str, str]) -> dict:
    stage_label = f"{label}-{user_count}-users"
    server_process = start_server(stage_label, extra_environment)
    memory_sampler = MemorySampler(server_process.pid)
    memory_sampler.start()
    csv_prefix = RESULTS_DIRECTORY / stage_label
    try:
        run_locust(csv_prefix, user_count, duration_seconds)
        health = fetch_health()
    finally:
        memory_sampler.should_stop.set()
        memory_sampler.join()
        shutdown_seconds = stop_server(server_process)
    endpoint_rows = read_stats(csv_prefix)
    return {
        "label": label, "users": user_count, "durationSeconds": duration_seconds,
        "peakRssMegabytes": round(memory_sampler.peak_rss_bytes / 1024 / 1024, 1),
        "peakServerCpuPercent": memory_sampler.peak_cpu_percent,
        "averageServerCpuPercent": round(sum(memory_sampler.cpu_samples) / max(1, len(memory_sampler.cpu_samples)), 1),
        "peakEventStreams": health["peakEventStreams"], "gracefulShutdownSeconds": shutdown_seconds,
        "endpoints": [
            {"name": row["Name"], "requests": int(row["Request Count"]), "failures": int(row["Failure Count"]),
             "p50": row["50%"], "p95": row["95%"], "p99": row["99%"], "max": row["Max Response Time"],
             "requestsPerSecond": round(float(row["Requests/s"]), 1)}
            for row in endpoint_rows
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", required=True)
    parser.add_argument("--users", type=int, nargs="+", default=[100, 250, 500])
    parser.add_argument("--duration-seconds", type=int, default=150)
    parser.add_argument("--server-env", action="append", default=[], help="KEY=VALUE for the server")
    arguments = parser.parse_args()
    extra_environment = dict(pair.split("=", 1) for pair in arguments.server_env)
    RESULTS_DIRECTORY.mkdir(parents=True, exist_ok=True)
    stage_summaries = []
    for user_count in arguments.users:
        print(f"=== stage {arguments.label}: {user_count} users for {arguments.duration_seconds}s", flush=True)
        stage_summaries.append(run_stage(arguments.label, user_count, arguments.duration_seconds, extra_environment))
        print(json.dumps(stage_summaries[-1], indent=2), flush=True)
    summary_path = RESULTS_DIRECTORY / f"{arguments.label}-summary.json"
    summary_path.write_text(json.dumps(stage_summaries, indent=2), encoding="utf-8")
    print(f"wrote {summary_path}")


if __name__ == "__main__":
    main()
