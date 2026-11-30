import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

CLIENT = Path(__file__).parent / "network_summary_client.py"
SUMMARY = {
    "sport": "ncaabb",
    "totalNetworks": 3,
    "networksByTrainingYear": [
        {"year": 2016, "networkCount": 3},
        {"year": 2017, "networkCount": 2},
    ],
    "networksByEvaluationYear": [{"year": 2023, "networkCount": 3}],
    "networksByTrainingYears": [
        {"years": [2016, 2017], "networkCount": 2},
        {"years": [2016], "networkCount": 1},
    ],
    "networksByEvaluationYears": [{"years": [2023], "networkCount": 3}],
}


@pytest.fixture
def server():
    class Handler(BaseHTTPRequestHandler):
        requests: list[str] = []
        status = 200
        body: object = SUMMARY

        def log_message(self, format, *args):
            pass

        def do_GET(self):
            self.requests.append(self.path)
            content = json.dumps(self.body).encode()
            self.send_response(self.status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever)
    thread.start()
    try:
        yield httpd, Handler
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join()


def _run(httpd, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(CLIENT),
            "--port",
            str(httpd.server_address[1]),
            "--sport",
            "ncaabb",
            *args,
        ],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def test_prints_a_readable_report(server) -> None:
    httpd, handler = server
    result = _run(httpd)
    assert result.returncode == 0, result.stderr
    assert handler.requests == ["/ncaabb/networks/summary"]
    assert "Total networks: 3" in result.stdout
    assert "Networks by training year:\n  2016: 3\n  2017: 2" in result.stdout
    assert "Networks by exact training years:\n  [2016, 2017]: 2" in result.stdout
    assert "Networks by exact evaluation years:\n  [2023]: 3" in result.stdout


def test_json_option_prints_the_response(server) -> None:
    httpd, _ = server
    result = _run(httpd, "--json")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == SUMMARY


def test_http_error_is_reported(server) -> None:
    httpd, handler = server
    handler.status = 500
    handler.body = {"message": "boom"}
    result = _run(httpd)
    assert result.returncode == 1
    assert "HTTP 500" in result.stderr


def test_unexpected_response_is_rejected(server) -> None:
    httpd, handler = server
    handler.body = ["not", "a", "summary"]
    result = _run(httpd)
    assert result.returncode == 1
    assert "Unexpected network summary response" in result.stderr
