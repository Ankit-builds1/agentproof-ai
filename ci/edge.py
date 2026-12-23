"""Stand in for a hosting edge in tests. Ends TLS for one host name and forwards to a local port."""

import select
import socket
import ssl
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread


def certificate(host: str, folder: Path) -> tuple[Path, Path]:
    cert, key = folder / "edge.crt", folder / "edge.key"
    args = ["-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1", "-subj", "/CN=" + host]
    files = ["-addext", "subjectAltName=DNS:" + host, "-keyout", str(key), "-out", str(cert)]
    subprocess.run(["openssl", "req", *args, *files], check=True, capture_output=True, timeout=30)
    return cert, key


def relay(outer: ssl.SSLSocket, inner: socket.socket) -> None:
    """Move bytes both ways in one thread. Python 3.12 cannot share a TLS socket."""
    other: dict[socket.socket, socket.socket] = {outer: inner, inner: outer}
    while True:
        ready = [outer] if outer.pending() else select.select([outer, inner], [], [], 60)[0]
        if not ready:
            return
        for source in ready:
            data = source.recv(65536)
            if not data:
                return
            other[source].sendall(data)


def serve(client: socket.socket, tls: ssl.SSLContext, port: int) -> None:
    with suppress(OSError), client:
        outer = tls.wrap_socket(client, server_side=True)
        inner = socket.create_connection(("127.0.0.1", port), timeout=60)
        with outer, inner:
            relay(outer, inner)


def listen(server: socket.socket, tls: ssl.SSLContext, port: int) -> None:
    with suppress(OSError):
        while True:
            client, _ = server.accept()
            Thread(target=serve, args=(client, tls, port), daemon=True).start()


@contextmanager
def edge(host: str, port: int) -> Iterator[tuple[str, str]]:
    """Yield the staging address and the certificate to trust."""
    with TemporaryDirectory() as folder, socket.create_server(("127.0.0.1", 0)) as server:
        cert, key = certificate(host, Path(folder))
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(cert, key)
        Thread(target=listen, args=(server, tls, port), daemon=True).start()
        yield f"127.0.0.1:{server.getsockname()[1]}", str(cert)
