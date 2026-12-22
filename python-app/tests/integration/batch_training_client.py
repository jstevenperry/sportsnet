"""Submit a batch request on an already-running Sportsneurd server."""

import argparse
import json
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, urlunsplit
from urllib.request import Request, urlopen
from uuid import UUID


def _positive_float(value: str) -> float:
    try:
        result = float(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be a positive number") from error
    if not 0 < result < float("inf"):
        raise argparse.ArgumentTypeError("must be a positive finite number")
    return result


def _port(value: str) -> int:
    try:
        port = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(
            "must be an integer from 1 to 65535"
        ) from error
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("must be an integer from 1 to 65535")
    return port


def _request_json(request: Request, timeout: float) -> tuple[int, object]:
    with urlopen(request, timeout=timeout) as response:
        return response.status, json.loads(response.read().decode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8287",
        help="Sportsneurd server origin (default: %(default)s)",
    )
    parser.add_argument(
        "--port",
        type=_port,
        help="Server port; overrides any port in --base-url",
    )
    parser.add_argument("--sport", choices=("ncaabb", "mlb", "nfl"), required=True)
    parser.add_argument(
        "--request", type=Path, required=True, help="Path to a JSON batch request body"
    )
    parser.add_argument(
        "--training-years",
        help="Optional comma-separated training-year override, e.g. 2022,2023",
    )
    parser.add_argument(
        "--evaluation-years",
        help="Optional comma-separated evaluation-year override, e.g. 2021",
    )
    parser.add_argument(
        "--timeout",
        type=_positive_float,
        default=3600.0,
        help="Deadline in seconds for submission and optional monitoring "
        "(default: %(default)s)",
    )
    parser.add_argument(
        "--poll-interval",
        type=_positive_float,
        default=2.0,
        help="Seconds between status checks (default: %(default)s)",
    )
    wait_options = parser.add_mutually_exclusive_group()
    wait_options.add_argument(
        "--wait",
        action="store_true",
        help="Poll server status until the batch finishes",
    )
    wait_options.add_argument(
        "--no-wait",
        dest="wait",
        action="store_false",
        help="Return after acceptance (default)",
    )
    parser.set_defaults(wait=False)
    args = parser.parse_args()

    try:
        body = json.loads(args.request.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        print(f"Cannot read JSON request {args.request}: {error}", file=sys.stderr)
        return 2
    if not isinstance(body, dict):
        print("Request JSON must be an object.", file=sys.stderr)
        return 2
    if args.training_years is not None:
        body["yearsToTrainNetwork"] = args.training_years
    if args.evaluation_years is not None:
        body["yearsToEvaluateNetwork"] = args.evaluation_years

    base_url = args.base_url.rstrip("/")
    if args.port is not None:
        try:
            parts = urlsplit(base_url)
            if not parts.scheme or not parts.hostname:
                raise ValueError("must include a scheme and hostname")
            netloc = parts.netloc
            if parts.port is not None:
                netloc = netloc.rsplit(":", 1)[0]
            elif netloc.endswith(":"):
                netloc = netloc[:-1]
            base_url = urlunsplit(parts._replace(netloc=f"{netloc}:{args.port}"))
        except ValueError as error:
            parser.error(f"invalid --base-url: {error}")
    url = f"{base_url}/{args.sport}/networks/batch"
    request = Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    deadline = time.monotonic() + args.timeout
    try:
        status, result = _request_json(request, args.timeout)
        print(f"HTTP {status}")
        print(json.dumps(result, indent=2, sort_keys=True))
        if status != 202 or not isinstance(result, dict):
            print("Unexpected batch submission response.", file=sys.stderr)
            return 1
        run_id = result.get("batchTrainingRunId")
        try:
            if not isinstance(run_id, str):
                raise ValueError("missing batchTrainingRunId")
            UUID(run_id)
        except ValueError:
            print("Batch response has an invalid batchTrainingRunId.", file=sys.stderr)
            return 1
        print(f"Batch training run ID: {run_id}", flush=True)
        if not args.wait:
            return 0

        status_url = f"{base_url}/status"
        last_snapshot: str | None = None
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                print(f"Timed out waiting for batch {run_id}.", file=sys.stderr)
                return 1
            _, status_payload = _request_json(
                Request(status_url, headers={"Accept": "application/json"}), remaining
            )
            runs = (
                status_payload.get("runs") if isinstance(status_payload, dict) else None
            )
            if not isinstance(runs, list) or not all(
                isinstance(entry, dict) for entry in runs
            ):
                print("Unexpected status response.", file=sys.stderr)
                return 1
            run = next(
                (entry for entry in runs if entry.get("correlationId") == run_id),
                None,
            )
            if run is not None:
                snapshot = json.dumps(run, sort_keys=True)
                if snapshot != last_snapshot:
                    last_snapshot = snapshot
                    print(snapshot, flush=True)
                if run.get("state") == "IDLE":
                    outcome = run.get("outcome")
                    if outcome == "COMPLETED":
                        print("Batch training completed.")
                        return 0
                    print(
                        f"Batch {run_id} did not complete successfully: "
                        f"outcome={outcome}, "
                        f"savedNetworks={run.get('savedNetworks')}. "
                        "Check server logs using the batch run ID for details.",
                        file=sys.stderr,
                    )
                    return 1
            time.sleep(min(args.poll_interval, max(0, deadline - time.monotonic())))
    except HTTPError as error:
        response_text = error.read().decode("utf-8", errors="replace")
        print(f"HTTP {error.code} {error.reason}\n{response_text}", file=sys.stderr)
    except (TimeoutError, URLError) as error:
        print(f"Batch request failed: {error}", file=sys.stderr)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        print(f"Server returned invalid JSON: {error}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
