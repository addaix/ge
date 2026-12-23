"""Media URL handling in ge.media.

Every connection, whatever its host and scheme, is opened to one local plain-HTTP
server, and the token is a fake.
"""

import http.client
import socket
import ssl
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest

from ge import media
from ge.media import _download_file, _media_request, _sanitize_filename, download_media

FAKE_TOKEN = "fake-token-for-tests"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 20


@pytest.fixture
def web(monkeypatch):
    """A local server standing for the whole web.

    ``web.redirects`` maps a path to the Location it answers with, ``web.bodies``
    a path to (status, headers, body); any other path is a small PNG. A path in
    ``web.slow_headers`` or ``web.slow_body`` answers a byte at a time, for 5 s.
    ``web.seen`` lists (scheme, host, port, path, Authorization) per request.
    """
    state = SimpleNamespace(
        redirects={}, redirect_status=302, bodies={}, seen=[], token_calls=0,
        slow_headers=set(), slow_body=set(), late_end=set(), tls_contexts=[],
    )
    opened = {}  # local port of a connection -> what the client meant to reach

    class Handler(BaseHTTPRequestHandler):
        def drip(self):
            try:
                for _ in range(100):
                    self.wfile.write(b"x")
                    time.sleep(0.05)
            except OSError:
                pass  # the client has gone

        def do_GET(self):
            target = opened[self.client_address[1]]
            state.seen.append(
                (*target, self.path, self.headers.get("Authorization"))
            )
            path = self.path.split("?")[0]
            if path in state.slow_headers:
                self.wfile.write(b"HTTP/1.0 200 OK\r\nX-Slow: ")
                return self.drip()
            if path in state.redirects:
                status, body = state.redirect_status, b""
                headers = {"Location": state.redirects[path]}
            else:
                status, headers, body = state.bodies.get(path, (200, {}, PNG))
            self.send_response(status)
            if path not in state.slow_body:
                headers = {"Content-Length": str(len(body)), **headers}
            if path in state.late_end:
                headers = {}
            for name, value in headers.items():
                self.send_header(name, value)
            if path in state.slow_body:
                self.send_header("Content-Length", "100000")
            self.end_headers()
            if path in state.slow_body:
                return self.drip()
            self.wfile.write(body)
            if path in state.late_end:
                self.wfile.flush()
                time.sleep(1.5)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()

    def connect_as(scheme):
        def connect(self):
            if scheme == "https":
                state.tls_contexts.append(self._context)
            sock = socket.socket()
            sock.bind(("127.0.0.1", 0))
            opened[sock.getsockname()[1]] = (scheme, self.host, self.port)
            sock.settimeout(5)
            sock.connect(server.server_address)
            self.sock = sock

        return connect

    def fake_token():
        state.token_calls += 1
        return FAKE_TOKEN

    monkeypatch.setattr(http.client.HTTPConnection, "connect", connect_as("http"))
    monkeypatch.setattr(http.client.HTTPSConnection, "connect", connect_as("https"))
    monkeypatch.setattr("urllib.request.getproxies", dict)
    monkeypatch.setattr(media, "gh_auth_token", fake_token)
    yield state
    server.shutdown()
    server.server_close()


def _hosts_with_token(web):
    return [host for _, host, _, _, auth in web.seen if auth]


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/user-attachments/assets/abcd-1234",
        "https://GitHub.COM/user-attachments/assets/abcd-1234",
        "https://raw.githubusercontent.com/o/r/main/a.png",
    ],
)
def test_media_url_github(web, tmp_path, url):
    assert _download_file(url, tmp_path / "f")
    assert (tmp_path / "f").read_bytes() == PNG
    [(scheme, _, port, _, auth)] = web.seen
    assert (scheme, port, auth) == ("https", 443, f"token {FAKE_TOKEN}")
    [context] = web.tls_contexts
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname


def test_media_url_header_is_unredirected(web):
    request = _media_request("https://github.com/a.png")
    assert "Authorization" in request.unredirected_hdrs
    assert "Authorization" not in request.headers


@pytest.mark.parametrize(
    "url",
    [
        # other hosts
        "https://github.com.example.org/a.png",
        "https://examplegithub.com/a.png",
        "https://github.example.org/a.png",
        "https://example.github.io/a.png",
        "https://sub.github.com/a.png",
        "https://xn--gthub-n4a.com/a.png",
        "https://g\u0131thub.com/a.png",
        "https://\uff47ithub.com/a.png",
        "https://github.com./a.png",
        "https://github.com:8443/a.png",
        "https://github.com:443/a.png",
        "https://user-images.githubusercontent.com/1/a.png",
        # other paths, queries, fragments
        "https://example.org/github.com/a.png",
        "https://example.org/a.png?from=https://github.com/",
        "https://example.org/a.png#github.com",
        # userinfo and unusual forms
        "https://github.com@example.org/a.png",
        "https://github.com:x@example.org/a.png",
        "https://user@github.com/a.png",
        "https://example.org@github.com/a.png",
        "https://github.com\\@example.org/a.png",
        "https://example.org\\@github.com/a.png",
        "https://example.org#@github.com/a.png",
        "https://example.org?@github.com/a.png",
        "https://github.com%2eexample.org/a.png",
        "https://github.com%00.example.org/a.png",
        "https://github.com\t.example.org/a.png",
        "https:///github.com/a.png",
        "https:github.com/a.png",
        # not https
        "http://github.com/a.png",
        "http://raw.githubusercontent.com/o/r/main/a.png",
    ],
)
def test_media_url_other(web, tmp_path, url):
    _download_file(url, tmp_path / "f")  # may fail
    assert _hosts_with_token(web) == []
    assert web.token_calls == 0


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/hosts",
        "FILE:///etc/hosts",
        "ftp://github.com/a.png",
        "data:image/png;base64,iVBORw0KGgo=",
        "gopher://github.com/a.png",
        "//github.com/a.png",
        "a.png",
        "-o/tmp/x",
        "",
    ],
)
def test_media_url_scheme(web, tmp_path, url):
    with pytest.raises(ValueError):
        _media_request(url)
    assert _download_file(url, tmp_path / "f") is False
    assert not (tmp_path / "f").exists()
    assert web.seen == []


@pytest.mark.parametrize(
    "location, host",
    [
        ("https://storage.example.org/signed?sig=1", "storage.example.org"),
        ("https://github.com.example.org/a.png", "github.com.example.org"),
        ("//storage.example.org/a.png", "storage.example.org"),
        ("http://github.com/a.png", "github.com"),
        ("https://github.com:8443/a.png", "github.com"),
        ("https://raw.githubusercontent.com/o/r/a.png", "raw.githubusercontent.com"),
    ],
)
def test_media_url_redirect_other_host(
    web, tmp_path, location, host
):
    web.redirects["/start"] = location
    assert _download_file("https://github.com/start", tmp_path / "f")
    assert (tmp_path / "f").read_bytes() == PNG
    first, second = web.seen
    assert first[4] == f"token {FAKE_TOKEN}"
    assert (second[1], second[4]) == (host, None)


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
def test_media_url_redirect_status(web, tmp_path, status):
    web.redirect_status = status
    web.redirects["/start"] = "https://storage.example.org/a.png"
    assert _download_file("https://github.com/start", tmp_path / "f")
    assert [bool(auth) for *_, auth in web.seen] == [True, False]


def test_media_url_redirect_loop(web, tmp_path):
    web.redirects["/start"] = "/start"
    assert _download_file("https://github.com/start", tmp_path / "f") is False


def test_media_url_redirect_same_host(web, tmp_path):
    web.redirects["/o/r/blob/a.png"] = "/o/r/raw/a.png"
    assert _download_file("https://github.com/o/r/blob/a.png", tmp_path / "f")
    assert _hosts_with_token(web) == ["github.com", "github.com"]


def test_media_url_redirect_there_and_back(web, tmp_path):
    web.redirects["/start"] = "https://storage.example.org/hop"
    web.redirects["/hop"] = "https://github.com/end"
    assert _download_file("https://github.com/start", tmp_path / "f")
    assert [bool(auth) for *_, auth in web.seen] == [True, False, False]


def test_media_url_redirect_to_github(web, tmp_path):
    web.redirects["/start"] = "https://github.com/end"
    assert _download_file("https://example.org/start", tmp_path / "f")
    assert len(web.seen) == 2
    assert _hosts_with_token(web) == []


@pytest.mark.parametrize("location", ["file:///etc/hosts", "ftp://example.org/a"])
def test_media_url_redirect_scheme(web, tmp_path, location):
    web.redirects["/start"] = location
    assert _download_file("https://github.com/start", tmp_path / "f") is False
    assert not (tmp_path / "f").exists()
    assert len(web.seen) == 1


def test_media_url_no_process(web, tmp_path, monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("a process was started")

    monkeypatch.setattr(subprocess, "Popen", refuse)
    assert _download_file("https://github.com/a.png", tmp_path / "f")


@pytest.mark.parametrize("error", [RuntimeError, EnvironmentError])
def test_media_url_without_gh_token(web, tmp_path, monkeypatch, error):
    def no_token():
        raise error("gh is missing, or not logged in")

    monkeypatch.setattr(media, "gh_auth_token", no_token)
    assert _download_file("https://github.com/a.png", tmp_path / "f")
    assert _hosts_with_token(web) == []


def test_failed_downloads_leave_no_file(web, tmp_path):
    web.bodies["/missing"] = (404, {}, b"<html>not found</html>")
    web.bodies["/empty"] = (200, {}, b"")
    web.bodies["/cut"] = (200, {"Content-Length": "1000", "Connection": "close"}, PNG)
    for path in ("missing", "empty", "cut"):
        assert _download_file(f"https://example.org/{path}", tmp_path / path) is False
    assert list(tmp_path.iterdir()) == []


def test_a_failed_download_keeps_the_earlier_file(web, tmp_path):
    web.bodies["/a.png"] = (503, {}, b"try later")
    (tmp_path / "a.png").write_bytes(PNG)
    assert _download_file("https://example.org/a.png", tmp_path / "a.png") is False
    assert (tmp_path / "a.png").read_bytes() == PNG


@pytest.mark.parametrize("part", ["slow_headers", "slow_body", "redirect"])
def test_a_slow_download_is_given_up(web, tmp_path, part):
    if part == "redirect":
        web.redirects["/slow"] = "https://example.org/next"
    getattr(web, "slow_body" if part == "redirect" else part).add("/slow")
    start = time.monotonic()
    ok = _download_file("https://example.org/slow", tmp_path / "f", max_seconds=2)
    assert ok is (part == "redirect")  # a redirect's own body is not waited for
    assert time.monotonic() - start < 4


def test_a_download_that_ends_too_late_changes_nothing(web, tmp_path):
    web.late_end.add("/a.png")
    (tmp_path / "a.png").write_bytes(b"earlier")
    url = "https://example.org/a.png"
    assert _download_file(url, tmp_path / "a.png", max_seconds=0.5) is False
    for thread in threading.enumerate():
        if "(work)" in thread.name:
            thread.join(10)
    assert (tmp_path / "a.png").read_bytes() == b"earlier"
    assert len(list(tmp_path.iterdir())) == 1


def test_nothing_is_requested_when_gh_was_too_slow(web, tmp_path, monkeypatch):
    monkeypatch.setattr(media, "gh_auth_token", lambda: time.sleep(0.3) or FAKE_TOKEN)
    url = "https://github.com/a.png"
    assert _download_file(url, tmp_path / "f", max_seconds=0.1) is False
    time.sleep(0.6)
    assert web.seen == []


@pytest.mark.parametrize("name", [".", "..", "..."])
def test_a_name_of_dots_is_not_used(web, tmp_path, name):
    result = download_media(f"![a](https://example.org/{name})", str(tmp_path / "out"))
    assert result["manifest"][0]["status"] == "ok"
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["unnamed.png"]
    assert [p.name for p in tmp_path.iterdir()] == ["out"]


def test_an_added_extension_does_not_take_a_used_name(web, tmp_path):
    result = download_media(
        "![a](https://example.org/a.png) ![b](https://example.org/a)", str(tmp_path)
    )
    names = [entry["local_path"] for entry in result["manifest"]]
    assert names == [str(tmp_path / "a.png"), str(tmp_path / "a_1.png")]


def test_an_added_extension_that_names_a_directory_is_a_failure(web, tmp_path):
    (tmp_path / "a.png").mkdir()
    result = download_media("![a](https://example.org/a)", str(tmp_path))
    assert result["manifest"][0]["status"] == "failed"
    assert [p.name for p in tmp_path.iterdir()] == ["a.png"]


@pytest.mark.parametrize(
    "name", ["a" * 300 + ".png", "a." + "b" * 300, "\u00e9" * 300, "a" * 252]
)
def test_a_long_name_is_shortened(web, tmp_path, name):
    result = download_media(
        f"![a](https://example.org/{name}) ![b](https://example.org/b/{name})",
        str(tmp_path),
    )
    assert [e["status"] for e in result["manifest"]] == ["ok", "ok"]
    assert len(list(tmp_path.iterdir())) == 2
    assert _sanitize_filename(f"https://example.org/{name}")[:9] == name[:9]


def test_a_long_data_url_is_a_failure_not_an_error(web, tmp_path):
    md = f"![x](data:image/png;base64,{'A' * 4000})"
    assert download_media(md, str(tmp_path))["manifest"][0]["status"] == "failed"


def test_a_directory_in_the_way_is_a_failure_not_an_error(web, tmp_path):
    assert _download_file("https://example.org/a.png", tmp_path) is False
    assert tmp_path.is_dir()


def test_non_ascii_path_is_fetched(web, tmp_path):
    assert _download_file("https://example.org/caf\u00e9.png", tmp_path / "f")
    assert web.seen[0][3] == "/caf%C3%A9.png"


def test_download_media_reports_each_url(web, tmp_path):
    result = download_media(
        "![a](https://github.com/a.png) ![b](https://example.org/github/b.png) "
        "![c](file:///etc/hosts)",
        str(tmp_path / "media"),
    )
    assert [e["status"] for e in result["manifest"]] == ["ok", "ok", "failed"]
    assert _hosts_with_token(web) == ["github.com"]
