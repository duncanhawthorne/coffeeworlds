from __future__ import annotations

import json
import socket
from typing import Any

from .Errors import JSONError, SocketError


def send_data(sock: socket.socket, data: Any) -> None:
    # serialize data
    try:
        data = json.dumps(data).encode("utf-8")
        data = str(len(data)).encode("ascii") + b"||" + data
    except Exception as err:
        sock.close()
        raise JSONError("The data could not be serialized to JSON.") from err
    # send data
    try:
        sock.sendall(data)
    except Exception as err:
        sock.close()
        raise SocketError("Connection is broken; data could not be sent!") from err


def receive_data(sock: socket.socket) -> Any:
    # Read the delimiter separately so fragmented headers and payloads are handled.
    try:
        header = b""
        while not header.endswith(b"||"):
            chunk = sock.recv(1)
            if not chunk:
                raise EOFError
            header += chunk
        size = int(header[:-2])
        if size < 0:
            raise ValueError

        chunks = []
        remaining = size
        while remaining:
            chunk = sock.recv(min(1024, remaining))
            if not chunk:
                raise EOFError
            chunks.append(chunk)
            remaining -= len(chunk)
        buf = b"".join(chunks)
    except Exception as err:
        sock.close()
        raise SocketError("Connection is broken; data could not be received!") from err
    # deserialize data
    try:
        data = json.loads(buf.decode("utf-8"))
        return data
    except Exception as err:
        sock.close()
        raise JSONError("The data could not be deserialized from JSON.") from err
