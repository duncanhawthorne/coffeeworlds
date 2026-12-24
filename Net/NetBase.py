from __future__ import annotations

import select
import socket
from typing import Any

from .Communicate import receive_data, send_data
from .Errors import JSONError, ServerError, SocketError


class Server:
    def __init__(self) -> None:
        self.sending_socket: socket.socket | None = None
        self.unconnected_socket: socket.socket | None = None
        self.connected_sockets: list[socket.socket] = []
        self.socketaddresses: dict[socket.socket, Any] = {}
        self.looping = False

    def input_func(
        self, sock: socket.socket, host: str, port: int, address: Any
    ) -> None:
        pass

    def output_func(
        self, sock: socket.socket, host: str, port: int, address: Any
    ) -> None:
        pass

    def connect_func(self, sock: socket.socket, host: str, port: int) -> None:
        pass

    def client_connect_func(
        self, sock: socket.socket, host: str, port: int, address: Any
    ) -> None:
        pass

    def client_disconnect_func(
        self, sock: socket.socket, host: str, port: int, address: Any
    ) -> None:
        pass

    def quit_func(self, host: str, port: int) -> None:
        pass

    def connect(self, host: str, port: int) -> None:
        self.host = host
        self.port = port
        try:
            self.unconnected_socket = socket.socket()
            self.unconnected_socket.bind((self.host, self.port))
            self.unconnected_socket.listen(5)
            self.connect_func(self.unconnected_socket, self.host, self.port)
        except Exception as err:
            if self.unconnected_socket is not None:
                self.unconnected_socket.close()
            raise ServerError(
                "Only one instance of the server on port "
                + str(self.port)
                + " may run at one time!"
            ) from err
        self.connected_sockets = []
        self.socketaddresses = {}
        self.looping = True

    def remove_socket(self, sock: socket.socket) -> None:
        address = self.socketaddresses.pop(sock, None)
        if sock in self.connected_sockets:
            self.connected_sockets.remove(sock)
        sock.close()
        if address is None:
            return
        self.client_disconnect_func(sock, self.host, self.port, address)

    def serve_forever(self) -> None:
        while self.looping:
            input_ready, _output_ready, _except_ready = select.select(
                [self.unconnected_socket] + self.connected_sockets, [], [], 1.0
            )
            for sock in input_ready:
                if sock == self.unconnected_socket:
                    # init socket
                    connected_socket, address = sock.accept()
                    self.connected_sockets.append(connected_socket)
                    self.socketaddresses[connected_socket] = address
                    self.client_connect_func(
                        connected_socket, self.host, self.port, address
                    )
                else:
                    try:
                        data = receive_data(sock)
                        address = self.socketaddresses[sock]
                        self.input_func(sock, self.host, self.port, address)
                    except (SocketError, JSONError, OSError, KeyError):
                        data = "client quit"
                    if data is not None:
                        if data == "client quit":
                            self.remove_socket(sock)
                            continue
                        self.sending_socket = sock
                        self.handle_data(data)

    def handle_data(self, data: Any) -> None:
        pass

    def send_data(self, data: Any) -> None:
        try:
            send_data(self.sending_socket, data)
            address = self.socketaddresses[self.sending_socket]
            self.input_func(self.sending_socket, self.host, self.port, address)
        except (SocketError, JSONError, OSError, KeyError):
            self.remove_socket(self.sending_socket)

    def quit(self) -> None:
        self.looping = False
        for s in self.connected_sockets[:]:
            self.remove_socket(s)
        if self.unconnected_socket is not None:
            self.unconnected_socket.close()
            self.unconnected_socket = None
        if hasattr(self, "host") and hasattr(self, "port"):
            self.quit_func(self.host, self.port)


class Client:
    def __init__(self) -> None:
        pass

    def connect(self, host: str, port: int) -> None:
        self.host = host
        self.port = port
        try:
            self.sock = socket.socket()
            self.sock.connect((self.host, self.port))
        except Exception as err:
            self.sock.close()
            raise SocketError(
                "The connection could not be opened.  It must be created first with a server object."
            ) from err

    def send_data(self, data: Any) -> None:
        send_data(self.sock, data)

    def receive_data(self) -> Any:
        data = receive_data(self.sock)
        return data

    def quit(self) -> None:
        send_data(self.sock, "client quit")
        self.sock.close()
