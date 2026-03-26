from __future__ import annotations

import json
import socket
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast


def send_command(
    socket_path: Path,
    payload: dict[str, Any],
    *,
    timeout: float = 2.0,
) -> dict[str, Any]:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(timeout)
        client.connect(str(socket_path))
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


class ControlSocketServer:
    def __init__(
        self,
        socket_path: Path,
        handler: Callable[[dict[str, Any]], dict[str, Any]],
    ) -> None:
        self.socket_path = socket_path
        self.handler = handler
        self._server: socket.socket | None = None

    def __enter__(self) -> ControlSocketServer:
        self.socket_path.parent.mkdir(parents=True, exist_ok=True)
        if self.socket_path.exists():
            self.socket_path.unlink()
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(str(self.socket_path))
        server.listen()
        server.settimeout(0.5)
        self._server = server
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        if self._server is not None:
            self._server.close()
        if self.socket_path.exists():
            self.socket_path.unlink()

    def serve_once(self) -> None:
        if self._server is None:
            raise RuntimeError("Control socket server is not running.")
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
