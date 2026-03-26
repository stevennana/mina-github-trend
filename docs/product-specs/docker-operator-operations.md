# Docker and operator operations

## Goal
Ship a host and Docker operator workflow that keeps the same CLI contract, mounted durable state, and visible logs across amd64 and arm64 environments.

## Trigger / Entry
An operator runs the service directly on the host or through Docker Compose.

## User-Visible Behavior
- provide a Dockerfile and a Compose path that run the same foreground daemon entrypoint
- mount persistent state, artifacts, workspaces, socket/runtime files, and logs outside the image
- document operator commands for build, start, logs, status, and stop in Docker
- keep `doctor`, `worker-smoke`, and logged runtime behavior meaningful inside and outside containers

## Validation
- the container can start with mounted volumes and reach the same daemon CLI surface
- operator documentation matches the actual image and Compose contract
- runtime startup proof remains part of the acceptance contract
