"""Headless check of the static site and the API-backed page."""
import functools
import http.server
import os
import socket
import threading
import time

import pytest

playwright = pytest.importorskip("playwright.sync_api")
uvicorn = pytest.importorskip("uvicorn")

from wafertest.api import DOCS, create_app  # noqa: E402


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def static_url():
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(Quiet, directory=str(DOCS)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()


@pytest.fixture(scope="module")
def live_url(path):
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(create_app(path), log_level="error"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{sock.getsockname()[1]}/"
    server.should_exit = True
    thread.join()


@pytest.fixture(scope="module")
def browser():
    with playwright.sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.mark.parametrize("mode", ["static_url", "live_url"])
@pytest.mark.parametrize("width", [320, 390, 1280])
def test_page(request, browser, mode, width):
    page = browser.new_page(viewport={"width": width, "height": 800})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.goto(request.getfixturevalue(mode))
    page.wait_for_selector("body[data-ready]")
    for section in ("yield", "pareto", "drift"):
        page.wait_for_selector(f"#{section} table")
    page.fill("#q", "pareto for lot 3 wafer 4")
    page.press("#q", "Enter")
    page.wait_for_selector("#answer table")
    assert "Parsed by rules" in page.inner_text("#status")
    assert "speed" in page.inner_text("#answer tbody tr:first-child")
    assert page.evaluate("document.documentElement.scrollWidth") <= width
    assert not errors
    page.fill("#q", "yield last week")
    page.press("#q", "Enter")
    page.wait_for_function("document.querySelector('#status').textContent.includes('not supported')")
    assert page.query_selector("#answer table") is None
    if os.environ.get("SHOTS"):
        page.fill("#q", "iddq drift")
        page.press("#q", "Enter")
        page.wait_for_timeout(900)
        page.screenshot(path=f"{os.environ['SHOTS']}/{mode}-{width}.png", full_page=True)
    page.close()


def test_reduced_motion(browser, static_url):
    for motion, expected in (("reduce", "none"), ("no-preference", "grow")):
        page = browser.new_page(reduced_motion=motion)
        page.goto(static_url)
        page.wait_for_selector("#yield .fill")
        assert page.eval_on_selector("#yield .fill", "e => getComputedStyle(e).animationName") == expected
        page.close()
