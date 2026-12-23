"""Print a summary of the saved networks for a sport, by training/evaluation years."""

import argparse
import json
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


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


def _format_years(years: object) -> str:
    return ", ".join(map(str, years)) if isinstance(years, list) else str(years)


def _format_report(summary: dict[str, object]) -> str:
    lines = [
        f"Network summary for {summary.get('sport')}",
        f"Total networks: {summary['totalNetworks']}",
    ]
    sections = (
        ("networksByTrainingYear", "Networks by training year", "year"),
        ("networksByEvaluationYear", "Networks by evaluation year", "year"),
        ("networksByTrainingYears", "Networks by exact training years", "years"),
        ("networksByEvaluationYears", "Networks by exact evaluation years", "years"),
    )
    for key, title, label in sections:
        entries = summary[key]
        if not isinstance(entries, list):
            raise ValueError(f"{key} is not a list")
        lines += ["", f"{title}:"]
        if not entries:
            lines.append("  (none)")
        for entry in entries:
            lines.append(
                f"  [{_format_years(entry[label])}]: {entry['networkCount']}"
                if label == "years"
                else f"  {entry[label]}: {entry['networkCount']}"
            )
    return "\n".join(lines) + "\n"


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
    parser.add_argument(
        "--sport", choices=("ncaabb", "mlb", "nfl", "cfb", "nba"), required=True
    )
    parser.add_argument(
        "--json", action="store_true", help="Print the raw JSON response instead"
    )
    parser.add_argument(
        "--timeout",
        type=_positive_float,
        default=60.0,
        help="Request deadline in seconds (default: %(default)s)",
    )
    args = parser.parse_args()

    base_url = args.base_url.rstrip("/")
    if args.port is not None:
        from urllib.parse import urlsplit, urlunsplit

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

    request = Request(
        f"{base_url}/{args.sport}/networks/summary",
        headers={"Accept": "application/json"},
    )
    try:
        with urlopen(request, timeout=args.timeout) as response:
            summary = json.loads(response.read().decode("utf-8"))
        if (
            not isinstance(summary, dict)
            or type(summary.get("totalNetworks")) is not int
        ):
            print("Unexpected network summary response.", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(summary, indent=2, sort_keys=True))
        else:
            sys.stdout.write(_format_report(summary))
        return 0
    except HTTPError as error:
        response_text = error.read().decode("utf-8", errors="replace")
        print(f"HTTP {error.code} {error.reason}\n{response_text}", file=sys.stderr)
    except (TimeoutError, URLError) as error:
        print(f"Network summary request failed: {error}", file=sys.stderr)
    except (UnicodeDecodeError, json.JSONDecodeError, KeyError, ValueError) as error:
        print(f"Server returned an invalid summary: {error}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
