"""HTTP client for the balldontlie API with process-wide request throttling."""

import logging
import threading
import time
from collections.abc import Callable, Mapping

import httpx

logger = logging.getLogger(__name__)

BALLDONTLIE_BASE_URL = "https://api.balldontlie.io"
REQUEST_INTERVAL_SECONDS = 15.0
REQUEST_TIMEOUT_SECONDS = 30.0
REQUEST_INTERVAL_ENV_VAR = "BALLDONTLIE_REQUEST_INTERVAL_SECONDS"


def request_interval_from_env(environ: Mapping[str, str]) -> float:
    """Return the request interval from the environment, or the default."""
    raw = environ.get(REQUEST_INTERVAL_ENV_VAR)
    if raw is None or not raw.strip():
        return REQUEST_INTERVAL_SECONDS
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(
            f"{REQUEST_INTERVAL_ENV_VAR} must be a number, got {raw!r}"
        ) from exc
    if value <= 0:
        raise ValueError(
            f"{REQUEST_INTERVAL_ENV_VAR} must be greater than 0, got {raw!r}"
        )
    return value


class RequestThrottle:
    """Ensures at least ``interval_seconds`` elapse between outbound requests."""

    def __init__(
        self,
        interval_seconds: float = REQUEST_INTERVAL_SECONDS,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._interval = interval_seconds
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        self._last_request: float | None = None

    def wait(self) -> None:
        with self._lock:
            if self._last_request is not None:
                remaining = self._last_request + self._interval - self._clock()
                if remaining > 0:
                    logger.info("Waiting for next request slot seconds=%.1f", remaining)
                    self._sleep(remaining)
            self._last_request = self._clock()


class BalldontlieClient:
    """Sends authenticated GET requests, waiting on the shared throttle first."""

    def __init__(
        self,
        *,
        api_token: str,
        throttle: RequestThrottle,
        base_url: str = BALLDONTLIE_BASE_URL,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._throttle = throttle
        self._http = httpx.Client(
            base_url=base_url,
            headers={"Authorization": api_token, "Accept": "application/json"},
            timeout=REQUEST_TIMEOUT_SECONDS,
            transport=transport,
        )

    def get(
        self, path: str, params: tuple[tuple[str, str], ...] = ()
    ) -> httpx.Response:
        self._throttle.wait()
        return self._http.get(path, params=params)

    def close(self) -> None:
        self._http.close()
