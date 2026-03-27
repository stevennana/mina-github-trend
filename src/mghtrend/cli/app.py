from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import cast

import typer
from rich.console import Console
from rich.json import JSON
from rich.panel import Panel
from rich.table import Table

from mghtrend.application.foundation import FoundationService
from mghtrend.config import Settings, ensure_regular_config_file, load_settings
from mghtrend.domain.runtime import RuntimeSnapshot
from mghtrend.infrastructure.control_socket import control_endpoint_files, send_command
from mghtrend.worker.main import run_worker

app = typer.Typer(
    help="Operate the mina-github-trend daemon.",
    no_args_is_help=True,
    pretty_exceptions_enable=False,
)
console = Console()
CONFIG_OPTION = typer.Option(None, "--config", help="Optional config path.")
FORCE_OPTION = typer.Option(False, "--force", help="Overwrite an existing config file.")
ONCE_OPTION = typer.Option(False, "--once", help="Run a bootstrap smoke cycle and exit.")
LOG_FILE_OPTION = typer.Option(
    None,
    "--log-file",
    help="Optional file path for operator-visible foreground daemon logs.",
)
DRY_RUN_OPTION = typer.Option(False, "--dry-run", help="Request a dry-run trigger.")
CANDIDATES_FILE_OPTION = typer.Option(
    None,
    "--candidates-file",
    help="Optional JSON file with injected discovery candidates for deterministic runs.",
)
REPO_OPTION = typer.Option(None, "--repo", help="Filter by repository full name.")
FOLLOW_OPTION = typer.Option(False, "--follow", help="Follow appended log lines.")
LINES_OPTION = typer.Option(20, "--lines", min=1, help="Number of trailing lines to show.")
STARTUP_TIMEOUT_SECONDS = 5.0
SHUTDOWN_TIMEOUT_SECONDS = 5.0


def _load_runtime(config: Path | None) -> tuple[Settings, FoundationService]:
    settings = load_settings(config)
    service = FoundationService(settings)
    service.ensure_runtime()
    return settings, service


def _require_explicit_config_file(config: Path | None) -> None:
    if config is None:
        return
    try:
        ensure_regular_config_file(config)
    except (FileNotFoundError, IsADirectoryError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(2) from exc


def _render_snapshot(title: str, snapshot: dict[str, object]) -> None:
    table = Table(title=title)
    table.add_column("Field")
    table.add_column("Value")
    for key, value in snapshot.items():
        table.add_row(key, "-" if value is None else str(value))
    console.print(table)


def _latest_log_file(settings: Settings) -> Path | None:
    daemon_candidates = list(settings.service.logs_dir.glob("daemon-*.log"))
    default_daemon_log = settings.service.logs_dir / "daemon.log"
    if default_daemon_log.exists():
        daemon_candidates.append(default_daemon_log)
    candidates = daemon_candidates or list(settings.service.logs_dir.glob("*.log"))
    if not candidates:
        return None
    candidates.sort(key=lambda path: (path.stat().st_mtime, path.name))
    return candidates[-1] if candidates else None


def _daemon_response(settings: Settings, command: dict[str, object]) -> dict[str, object] | None:
    try:
        return send_command(settings.socket_path, command)
    except OSError:
        return None


def _pid_running(settings: Settings) -> bool:
    pid = _read_pid(settings)
    if pid is None:
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    if not _heartbeat_fresh(settings):
        return False
    return True


def _heartbeat_fresh(settings: Settings) -> bool:
    if not settings.heartbeat_file.exists():
        return False
    max_age = max(settings.runtime.heartbeat_seconds * 3, 2.0)
    age_seconds = time.time() - settings.heartbeat_file.stat().st_mtime
    return age_seconds <= max_age


def _read_pid(settings: Settings) -> int | None:
    if not settings.pid_file.exists():
        return None
    try:
        return int(settings.pid_file.read_text(encoding="utf-8").strip())
    except ValueError:
        return None


def _load_candidates_payload(path: Path) -> list[dict[str, object]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError("Candidates file must contain a JSON array.")
    if not all(isinstance(item, dict) for item in payload):
        raise ValueError("Each candidate entry must be a JSON object.")
    return [cast(dict[str, object], item) for item in payload]


def _load_snapshot_payload(
    settings: Settings,
    service: FoundationService,
    *,
    command: str,
) -> dict[str, object]:
    response = _daemon_response(settings, {"command": command})
    if response and isinstance(response.get("snapshot"), dict):
        return cast(dict[str, object], response["snapshot"])
    return _reconcile_stale_runtime_state(settings, service).to_dict()


def _reconcile_stale_runtime_state(
    settings: Settings,
    service: FoundationService,
) -> RuntimeSnapshot:
    pid_running = _pid_running(settings)
    runtime_files_exist = settings.pid_file.exists() or any(
        path.exists() for path in control_endpoint_files(settings.socket_path)
    )
    snapshot = service.store.load_snapshot()
    if pid_running:
        return snapshot
    if runtime_files_exist or snapshot.status != "stopped":
        return service.reconcile_stale_runtime(
            daemon_running=False,
            last_error="Recovered stale runtime state after the daemon process disappeared.",
        )
    return snapshot


def _wait_for_daemon_ready(
    settings: Settings,
    service: FoundationService,
    *,
    timeout_seconds: float = STARTUP_TIMEOUT_SECONDS,
) -> dict[str, object] | None:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        response = _daemon_response(settings, {"command": "status"})
        if response and isinstance(response.get("snapshot"), dict):
            return cast(dict[str, object], response["snapshot"])
        snapshot = service.store.load_snapshot().to_dict()
        if _pid_running(settings) and snapshot.get("status") in {"starting", "idle"}:
            return snapshot
        time.sleep(0.1)
    return None


def _wait_for_shutdown(
    settings: Settings,
    service: FoundationService,
    *,
    timeout_seconds: float = SHUTDOWN_TIMEOUT_SECONDS,
) -> bool:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        snapshot = _load_snapshot_payload(settings, service, command="status")
        if snapshot.get("status") == "stopped" and not _pid_running(settings):
            return True
        time.sleep(0.1)
    return False


@app.command("init")
def init_app(
    config: Path | None = CONFIG_OPTION,
    force: bool = FORCE_OPTION,
) -> None:
    """Create the default config and runtime directories."""
    settings, service = _load_runtime(config)
    config_path = service.initialize_config(force=force)
    console.print(
        Panel.fit(
            f"Created config at [bold]{config_path}[/bold]\n"
            "Next: export `LLM_BASE`, `TOKEN`, `MODEL`, `SITE_URL`, and `API_KEY`, "
            "then run `mghtrend validate-config`.",
            title="Initialized",
        )
    )


@app.command("validate-config")
def validate_config(config: Path | None = CONFIG_OPTION) -> None:
    """Validate config syntax, directories, and required runtime secrets."""
    _require_explicit_config_file(config)
    _, service = _load_runtime(config)
    result = service.validate()
    table = Table(title="Validation")
    table.add_column("Check")
    table.add_column("Result")
    for name, status in result.checks:
        table.add_row(name, status)
    console.print(table)
    for warning in result.warnings:
        console.print(f"[yellow]Warning:[/yellow] {warning}")
    if result.errors:
        for error in result.errors:
            console.print(f"[red]Error:[/red] {error}")
        raise typer.Exit(1)
    console.print("[green]Configuration is valid for the current mode.[/green]")


@app.command("show-config")
def show_config(config: Path | None = CONFIG_OPTION) -> None:
    """Show the effective config with secrets redacted."""
    _require_explicit_config_file(config)
    settings, _ = _load_runtime(config)
    console.print(JSON.from_data(settings.redacted_dict()))


@app.command()
def doctor(config: Path | None = CONFIG_OPTION) -> None:
    """Print the current runtime status."""
    _require_explicit_config_file(config)
    settings, service = _load_runtime(config)
    report = service.doctor_report()
    result = report["validation"]
    snapshot = report["snapshot"]

    summary = Table(title="Doctor summary")
    summary.add_column("Field")
    summary.add_column("Value", overflow="fold")
    summary.add_row("Config path", str(report["config_path"]))
    summary.add_row("Database", str(report["database_path"]))
    summary.add_row("Socket path", str(settings.socket_path))
    summary.add_row("PID file", str(settings.pid_file))
    summary.add_row("Validation", "ok" if result.ok else "errors present")
    console.print(summary)
    checks = Table(title="Doctor checks")
    checks.add_column("Check")
    checks.add_column("Status", overflow="fold")
    for name, status in result.checks:
        checks.add_row(name, status)
    console.print(checks)
    console.print(f"Config path: {report['config_path']}")
    console.print(f"Database path: {report['database_path']}")
    console.print(f"Socket path: {settings.socket_path}")
    console.print(f"PID file: {settings.pid_file}")
    for name, status in result.checks:
        console.print(f"Check {name}: {status}")
    _render_snapshot("Runtime snapshot", snapshot.to_dict())
    if result.warnings:
        for warning in result.warnings:
            console.print(f"[yellow]Warning:[/yellow] {warning}")
    if result.errors:
        for error in result.errors:
            console.print(f"[red]Error:[/red] {error}")
        raise typer.Exit(1)


@app.command()
def run(
    config: Path | None = CONFIG_OPTION,
    once: bool = ONCE_OPTION,
    log_file: Path | None = LOG_FILE_OPTION,
) -> None:
    """Run the daemon in the foreground."""
    _require_explicit_config_file(config)
    exit_code = run_worker(
        config_path=config,
        serve=not once,
        once=once,
        log_file=log_file,
        log_level=None,
    )
    raise typer.Exit(exit_code)


@app.command()
def start(config: Path | None = CONFIG_OPTION) -> None:
    """Start the background daemon."""
    _require_explicit_config_file(config)
    settings, service = _load_runtime(config)
    if _daemon_response(settings, {"command": "status"}):
        console.print("[yellow]Daemon is already running.[/yellow]")
        raise typer.Exit(0)
    if not _pid_running(settings):
        service.reconcile_stale_runtime(daemon_running=False)

    log_file = settings.service.logs_dir / f"daemon-{time.strftime('%Y%m%d-%H%M%S')}.log"
    command = [
        sys.executable,
        "-m",
        "mghtrend.worker.main",
        "--serve",
        "--config",
        str(settings.config_path),
        "--log-file",
        str(log_file),
    ]
    env = os.environ.copy()
    src_root = str(Path(__file__).resolve().parents[3] / "src")
    if "PYTHONPATH" in env:
        env["PYTHONPATH"] = f"{src_root}{os.pathsep}{env['PYTHONPATH']}"
    else:
        env["PYTHONPATH"] = src_root
    process = subprocess.Popen(command, start_new_session=True, env=env)
    snapshot = _wait_for_daemon_ready(settings, service)
    if snapshot is not None:
        console.print(
            Panel.fit(
                f"Started daemon PID [bold]{process.pid}[/bold]\n"
                f"Log file: [bold]{log_file}[/bold]",
                title="Daemon started",
            )
        )
        return
    if process.poll() is None:
        os.kill(process.pid, signal.SIGTERM)
        time.sleep(0.2)
    service.cleanup_stale_runtime_files()
    service.mark_stopped(last_error="Daemon failed to start the control plane.")
    console.print(f"[red]Daemon failed to start. Check {log_file}[/red]")
    raise typer.Exit(1)


@app.command()
def stop(
    config: Path | None = CONFIG_OPTION,
    force: bool = FORCE_OPTION,
) -> None:
    """Stop the background daemon."""
    _require_explicit_config_file(config)
    settings, service = _load_runtime(config)
    response = _daemon_response(settings, {"command": "stop"})
    if not force and response:
        if not _wait_for_shutdown(settings, service):
            console.print("[red]Daemon did not stop before the timeout.[/red]")
            raise typer.Exit(1)
        console.print("[green]Daemon stopped.[/green]")
        return

    pid = _read_pid(settings)
    if not force and pid is not None:
        os.kill(pid, signal.SIGTERM)
        if not _wait_for_shutdown(settings, service):
            console.print("[red]Daemon did not stop before the timeout.[/red]")
            raise typer.Exit(1)
        console.print("[green]Daemon stopped via PID fallback.[/green]")
        return

    if force and pid is not None:
        os.kill(pid, signal.SIGKILL)
        _wait_for_shutdown(settings, service)
        service.reconcile_stale_runtime(
            daemon_running=False,
            last_error="Force stop issued from CLI.",
        )
        console.print(f"[yellow]Force-stopped daemon PID {pid}.[/yellow]")
        return

    if force:
        service.reconcile_stale_runtime(daemon_running=False)
        console.print("[yellow]Daemon is not running.[/yellow]")
        return

    console.print("[yellow]Daemon is not running.[/yellow]")


@app.command()
def restart(config: Path | None = CONFIG_OPTION) -> None:
    """Restart the background daemon."""
    _require_explicit_config_file(config)
    stop(config=config, force=False)
    start(config=config)


@app.command()
def status(config: Path | None = CONFIG_OPTION) -> None:
    """Show daemon status."""
    _require_explicit_config_file(config)
    settings, service = _load_runtime(config)
    snapshot = _load_snapshot_payload(settings, service, command="status")
    _render_snapshot("Daemon status", snapshot)


@app.command()
def current(config: Path | None = CONFIG_OPTION) -> None:
    """Show the current daemon step and selected repo if any."""
    _require_explicit_config_file(config)
    settings, service = _load_runtime(config)
    snapshot = _load_snapshot_payload(settings, service, command="current")
    _render_snapshot("Current activity", snapshot)


@app.command()
def trigger(
    config: Path | None = CONFIG_OPTION,
    dry_run: bool = DRY_RUN_OPTION,
    candidates_file: Path | None = CANDIDATES_FILE_OPTION,
) -> None:
    """Request an immediate run from the background daemon."""
    _require_explicit_config_file(config)
    settings, _ = _load_runtime(config)
    command: dict[str, object] = {"command": "trigger", "dry_run": dry_run}
    if candidates_file is not None:
        try:
            command["candidates"] = _load_candidates_payload(candidates_file)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            console.print(f"[red]Could not load candidates file: {exc}[/red]")
            raise typer.Exit(1) from exc

    response = _daemon_response(settings, command)
    if response is None:
        console.print("[red]Daemon is not running.[/red]")
        raise typer.Exit(1)
    if not bool(response.get("ok")):
        console.print(
            f"[yellow]{response.get('message', 'Trigger was not accepted.')}[/yellow]"
        )
        raise typer.Exit(2)
    console.print(f"[green]{response.get('message', 'Trigger accepted.')}[/green]")


@app.command()
def cleanup(config: Path | None = CONFIG_OPTION) -> None:
    """Remove stale workspaces and runtime files."""
    _require_explicit_config_file(config)
    _, service = _load_runtime(config)
    removed_workspaces = service.cleanup_stale_workspaces()
    removed_runtime = service.cleanup_stale_runtime_files()
    console.print(
        Panel.fit(
            f"Removed {len(removed_workspaces)} stale workspaces\n"
            f"Removed {len(removed_runtime)} runtime files",
            title="Cleanup complete",
        )
    )


@app.command()
def history(
    config: Path | None = CONFIG_OPTION,
    repo: str | None = REPO_OPTION,
) -> None:
    """Show recent run history."""
    _require_explicit_config_file(config)
    _, service = _load_runtime(config)
    rows = service.store.list_runs(repo=repo)
    if not rows:
        console.print("[yellow]No runs have been recorded yet.[/yellow]")
        return
    table = Table(title="Run history")
    table.add_column("Run ID")
    table.add_column("Trigger")
    table.add_column("Status")
    table.add_column("Started")
    table.add_column("Repo")
    table.add_column("Retained Note", overflow="fold")
    table.add_column("Final Error", overflow="fold")
    for row in rows:
        table.add_row(
            row.run_id,
            row.trigger_type,
            row.status,
            row.started_at,
            row.selected_repo or "-",
            row.note_path or "-",
            row.error_message or "-",
        )
    console.print(table)
    for row in rows:
        if row.note_path is not None:
            console.print(f"{row.run_id} retained note: {row.note_path}")
        if row.published_note_id is not None:
            console.print(f"{row.run_id} published note id: {row.published_note_id}")
        if row.published_owner_url is not None:
            console.print(f"{row.run_id} owner url: {row.published_owner_url}")
        if row.published_public_url is not None:
            console.print(f"{row.run_id} public url: {row.published_public_url}")
        if row.error_message is not None:
            console.print(f"{row.run_id} final error: {row.error_message}")


@app.command()
def logs(
    config: Path | None = CONFIG_OPTION,
    follow: bool = FOLLOW_OPTION,
    lines: int = LINES_OPTION,
) -> None:
    """Print recent daemon logs."""
    _require_explicit_config_file(config)
    settings, _ = _load_runtime(config)
    log_file = _latest_log_file(settings)
    if log_file is None:
        console.print("[yellow]No log files found.[/yellow]")
        return
    console.print(f"[bold]Log file:[/bold] {log_file}")
    content = log_file.read_text(encoding="utf-8").splitlines()
    for line in content[-lines:]:
        console.print(line)
    if not follow:
        return
    with log_file.open("r", encoding="utf-8") as handle:
        handle.seek(0, os.SEEK_END)
        try:
            while True:
                line = handle.readline()
                if line:
                    console.print(line.rstrip())
                else:
                    time.sleep(0.2)
        except KeyboardInterrupt:
            return


def main() -> None:
    app()
