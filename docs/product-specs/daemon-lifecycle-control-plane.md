# Daemon lifecycle and control plane

## Goal
Provide a production-style daemon runtime with foreground and background modes, Unix socket control, runtime status inspection, and graceful shutdown semantics across macOS, Linux, and Docker.

## Trigger / Entry
An operator runs lifecycle commands such as `start`, `run`, `status`, `current`, `stop`, or `restart`.

## User-Visible Behavior
- support foreground daemon mode and background daemon mode
- expose lifecycle commands through the CLI and route background control through a Unix domain socket
- write runtime state including PID, current step, current run id, current repository, and next scheduled run
- support graceful shutdown and forced termination paths
- keep status and current inspection available while the daemon is idle or actively processing
- if the daemon disappears after a forced kill or crash, `status` and `current` reconcile stale runtime state instead of reporting a phantom live daemon
- on the next startup after a forced stop or crash, the daemon repairs stale runtime files and removes stale workspaces before resuming idle service

## Validation
- daemon lifecycle commands work end-to-end in substance
- runtime state stays consistent across start, stop, and restart flows
- abrupt-stop recovery is operator-visible and deterministic across `status`, `current`, and the next startup
- `make worker-smoke` and required CLI tests prove the startup path is viable
