"""Tests for the ``wait_for`` step, against real sockets on this machine."""
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from test_pioneer import RunOptions, execute_yaml, lint_yaml
from test_pioneer.executor.time import wait_for
from test_pioneer.executor.time.wait_for import wait_until_ready


@pytest.fixture(autouse=True)
def short_pauses(monkeypatch):
    """Try more often than a real workflow does."""
    monkeypatch.setattr(wait_for, "_PAUSE_SECONDS", 0.02)


@pytest.fixture
def site():
    """A server that answers 503 to its first request and then the status named by the path."""
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # pylint: disable=invalid-name  # the name http.server calls
            seen.append(self.path)
            self.send_response(503 if len(seen) == 1 else int(self.path.rsplit("/", 1)[1].split("?")[0]))
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *_args):
            """Keep the test output clean."""

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}", seen
    server.shutdown()
    server.server_close()
    thread.join()


def _free_port() -> int:
    """Return a port that nothing listens on."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class TestUrl:
    def test_it_waits_until_the_server_is_healthy(self, site):
        address, seen = site
        assert wait_until_ready({"wait_for": {"url": f"{address}/200?deep=1"}, "timeout": 20}) is True
        assert seen == ["/200?deep=1", "/200?deep=1"]

    def test_a_redirect_counts_as_an_answer_unless_a_status_is_asked_for(self, site):
        address, _seen = site
        assert wait_until_ready({"wait_for": {"url": f"{address}/302"}, "timeout": 20}) is True
        assert wait_until_ready({"wait_for": {"url": f"{address}/302", "status": 200}, "timeout": 1}) is False

    def test_a_status_can_be_one_that_is_an_error_otherwise(self, site):
        address, _seen = site
        assert wait_until_ready({"wait_for": {"url": f"{address}/401", "status": 401}, "timeout": 20}) is True


class TestPortAndFile:
    def test_an_open_port_is_ready(self, site):
        port = int(site[0].rsplit(":", 1)[1])
        assert wait_until_ready({"wait_for": {"port": port, "host": "127.0.0.1"}, "timeout": 20}) is True

    def test_a_file_that_appears_is_ready(self):
        timer = threading.Timer(0.1, Path("ready.txt").touch)
        timer.start()
        assert wait_until_ready({"wait_for": {"file": "ready.txt"}, "timeout": 20}) is True
        timer.join()

    def test_giving_up_names_the_target_and_the_last_problem(self):
        port = _free_port()
        workflow = f"jobs:\n  steps:\n    - name: up\n      wait_for: {{port: {port}}}\n      timeout: 1\n"
        result = execute_yaml(workflow, "String", RunOptions(report_formats=[]))
        message = result.steps[0].message
        assert result.status.value == "failed"
        assert message.startswith(f"the step timed out after 1 s: port {port} is not ready: ")


@pytest.mark.parametrize("target", [
    None, "http://127.0.0.1", {}, {"port": 80, "file": "x"}, {"url": "ftp://127.0.0.1/x"}, {"url": "http://"},
    {"url": "http://127.0.0.1", "status": "200"}, {"port": "80"}, {"port": 80, "host": 1}, {"file": ""},
])
def test_a_target_that_cannot_be_used_fails_at_once(target):
    assert wait_until_ready({"wait_for": target}) is False


@pytest.mark.parametrize(("target", "codes"), [
    ("{url: 'http://127.0.0.1:1/'}", []),
    ("{port: 80, host: localhost}", []),
    ("{file: out.txt}", []),
    ("{}", ["wait-for-target"]),
    ("{port: 80, file: x}", ["wait-for-target"]),
    ("{url: 'ftp://x'}", ["wait-for-target"]),
    ("{file: x, status: 200}", ["unused-field"]),
    ("{port: 80, hots: x}", ["unknown-key"]),
    ("{port: '80'}", ["schema-type"]),
    ("80", ["schema-type"]),
])
def test_validate_checks_the_target(target, codes):
    result = lint_yaml(f"jobs:\n  steps:\n    - name: up\n      wait_for: {target}\n", yaml_type="String")
    assert [problem.code for problem in result.diagnostics] == codes
