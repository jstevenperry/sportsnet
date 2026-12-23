"""Port selection for the HTTP listener."""

import errno
import socket

from sportsneurd.domain.errors import SportsneurdError


class NoFreePortError(SportsneurdError):
    """Raised when every port in the configured range is in use."""


def bind_first_free_port(host: str, start: int, end: int) -> socket.socket:
    """Bind and return a listening socket on the first free port in [start, end]."""
    for port in range(start, end + 1):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # Lets a port in TIME_WAIT from a closed connection be reused.
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
        except OSError as error:
            sock.close()
            if error.errno in (errno.EADDRINUSE, errno.EACCES):
                continue
            raise
        sock.listen(128)
        return sock
    raise NoFreePortError(f"no free port in range {start}-{end} on {host}")
