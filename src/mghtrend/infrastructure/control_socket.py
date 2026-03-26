from __future__ import annotations

import json
import shutil
import socket
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast
from uuid import uuid4


def _metadata_path(socket_path: Path) -> Path:
    return Path(f"{socket_path}.control.json")


def _requests_dir(socket_path: Path) -> Path:
    return Path(f"{socket_path}.requests")


def control_endpoint_files(socket_path: Path) -> tuple[Path, Path, Path]:
    return (socket_path, _metadata_path(socket_path), _requests_dir(socket_path))


def _remove_endpoint_path(path: Path) -> None:
    if not path.exists():
        return
    if path.is_dir():
        shutil.rmtree(path)
        return
    path.unlink()


def _send_over_network_socket(
    client: socket.socket,
    payload: dict[str, Any],
) -> dict[str, Any]:
    client.sendall(json.dumps(payload).encode("utf-8"))
    client.shutdown(socket.SHUT_WR)
    chunks: list[bytes] = []
    while True:
        data = client.recv(65536)
        if not data:
            break
        chunks.append(data)
    if not chunks:
        return {}
    return cast(dict[str, Any], json.loads(b"".join(chunks).decode("utf-8")))


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload), encoding="utf-8")


def send_command(
    socket_path: Path,
    payload: dict[str, Any],
    *,
    timeout: float = 2.0,
) -> dict[str, Any]:
    if socket_path.exists():
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(timeout)
            client.connect(str(socket_path))
            return _send_over_network_socket(client, payload)

    metadata_path = _metadata_path(socket_path)
    if not metadata_path.exists():
        raise FileNotFoundError(socket_path)

    metadata = cast(dict[str, Any], json.loads(metadata_path.read_text(encoding="utf-8")))
    transport = str(metadata["transport"])
    if transport == "tcp":
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
            client.settimeout(timeout)
            client.connect(("127.0.0.1", int(metadata["port"])))
            return _send_over_network_socket(client, payload)
    if transport != "file":
        raise OSError(f"Unsupported control transport: {transport}")

    requests_dir = Path(str(metadata["requests_dir"]))
    request_id = uuid4().hex
    request_path = requests_dir / f"{request_id}.request.json"
    response_path = requests_dir / f"{request_id}.response.json"
    _write_json(request_path, payload)

    deadline = time.monotonic() + timeout
    try:
        while time.monotonic() < deadline:
            if response_path.exists():
                response = cast(
                    dict[str, Any],
                    json.loads(response_path.read_text(encoding="utf-8")),
                )
                response_path.unlink()
                return response
            time.sleep(0.05)
    finally:
        if request_path.exists():
            request_path.unlink()
        if response_path.exists():
            response_path.unlink()
    raise TimeoutError("Timed out waiting for file-based control response.")


class ControlSocketServer:
    def __init__(
        self,
        socket_path: Path,
        handler: Callable[[dict[str, Any]], dict[str, Any]],
    ) -> None:
        self.socket_path = socket_path
        self.handler = handler
        self._server: socket.socket | None = None
        self._requests_dir: Path | None = None
        self.endpoint_description = str(socket_path)

    def __enter__(self) -> ControlSocketServer:
        self.socket_path.parent.mkdir(parents=True, exist_ok=True)
        for path in control_endpoint_files(self.socket_path):
            _remove_endpoint_path(path)

        server: socket.socket | None = None
        try:
            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            server.bind(str(self.socket_path))
            server.listen()
            server.settimeout(0.5)
            self._server = server
            self.endpoint_description = str(self.socket_path)
            return self
        except PermissionError:
            if server is not None:
                server.close()

        server = None
        try:
            server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            server.bind(("127.0.0.1", 0))
            server.listen()
            server.settimeout(0.5)
            self._server = server
            port = int(server.getsockname()[1])
            _write_json(_metadata_path(self.socket_path), {"transport": "tcp", "port": port})
            self.endpoint_description = f"tcp://127.0.0.1:{port}"
            return self
        except PermissionError:
            if server is not None:
                server.close()

        self._requests_dir = _requests_dir(self.socket_path)
        self._requests_dir.mkdir(parents=True, exist_ok=True)
        _write_json(
            _metadata_path(self.socket_path),
            {"transport": "file", "requests_dir": str(self._requests_dir)},
        )
        self.endpoint_description = f"file://{self._requests_dir}"
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        if self._server is not None:
            self._server.close()
        for path in control_endpoint_files(self.socket_path):
            _remove_endpoint_path(path)

    def serve_once(self) -> None:
        if self._server is not None:
            try:
                conn, _ = self._server.accept()
            except TimeoutError:
                return
            with conn:
                chunks: list[bytes] = []
                while True:
                    data = conn.recv(65536)
                    if not data:
                        break
                    chunks.append(data)
                payload = json.loads(b"".join(chunks).decode("utf-8")) if chunks else {}
                response = self.handler(payload)
                conn.sendall(json.dumps(response).encode("utf-8"))
            return

        if self._requests_dir is None:
            raise RuntimeError("Control socket server is not running.")

        request_paths = sorted(self._requests_dir.glob("*.request.json"))
        if not request_paths:
            return
        request_path = request_paths[0]
        response_path = request_path.with_name(
            request_path.name.replace(".request.json", ".response.json")
        )
        payload = cast(dict[str, Any], json.loads(request_path.read_text(encoding="utf-8")))
        response = self.handler(payload)
        _write_json(response_path, response)
        request_path.unlink()
