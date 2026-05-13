"""pytest plugin: block LLM API calls at runtime.

Activated automatically via pytest11 entry point. To opt-out for a whole run
set ALLOW_LLM_IN_TESTS=1; for a single test add @pytest.mark.allow_llm.
"""
from __future__ import annotations

import os
import subprocess
from typing import Any

import pytest

_LLM_HOSTS = ("api.anthropic.com", "api.openai.com")
_ENV_OVERRIDE = "ALLOW_LLM_IN_TESTS"


class LLMCallBlocked(RuntimeError):
    """Raised when a test makes a real LLM call without a mock."""


def _global_override() -> bool:
    return os.environ.get(_ENV_OVERRIDE) == "1"


_per_test_override = False


def _allowed() -> bool:
    return _global_override() or _per_test_override


def _is_claude_cli(args: Any) -> bool:
    if not isinstance(args, (list, tuple)) or not args:
        return False
    first = args[0]
    if isinstance(first, (list, tuple)) and first:
        first = first[0]
    if not isinstance(first, str):
        return False
    return first == "claude" or first.endswith("/claude")


def _is_llm_url(url: Any) -> bool:
    if not isinstance(url, str):
        url = str(url)
    return any(host in url for host in _LLM_HOSTS)


def _install_subprocess_guard() -> None:
    orig_run = subprocess.run
    orig_popen = subprocess.Popen

    def guarded_run(args, *a, **kw):
        if not _allowed() and _is_claude_cli(args):
            raise LLMCallBlocked(
                "LLM call from test detected (subprocess.run claude ...). "
                "Mock subprocess.run or the caller. "
                f"Override with {_ENV_OVERRIDE}=1 or @pytest.mark.allow_llm."
            )
        return orig_run(args, *a, **kw)

    def guarded_popen(args, *a, **kw):
        if not _allowed() and _is_claude_cli(args):
            raise LLMCallBlocked(
                "LLM call from test detected (subprocess.Popen claude ...). "
                "Mock subprocess.Popen or the caller."
            )
        return orig_popen(args, *a, **kw)

    subprocess.run = guarded_run  # type: ignore[assignment]
    subprocess.Popen = guarded_popen  # type: ignore[assignment]


def _install_http_guard() -> None:
    """Patch httpx and requests to block calls to LLM provider hosts."""
    try:
        import httpx  # type: ignore
        orig_send = httpx.Client.send

        def guarded_send(self, request, *a, **kw):
            if not _allowed() and _is_llm_url(request.url):
                raise LLMCallBlocked(
                    f"LLM HTTP call blocked: {request.url}. "
                    "Mock the SDK client or use respx. "
                    f"Override with {_ENV_OVERRIDE}=1."
                )
            return orig_send(self, request, *a, **kw)

        httpx.Client.send = guarded_send  # type: ignore[assignment]
    except ImportError:
        pass

    try:
        import requests  # type: ignore
        orig_request = requests.sessions.Session.request

        def guarded_request(self, method, url, *a, **kw):
            if not _allowed() and _is_llm_url(url):
                raise LLMCallBlocked(
                    f"LLM HTTP call blocked: {url}. "
                    "Mock the SDK client. "
                    f"Override with {_ENV_OVERRIDE}=1."
                )
            return orig_request(self, method, url, *a, **kw)

        requests.sessions.Session.request = guarded_request  # type: ignore[assignment]
    except ImportError:
        pass


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "allow_llm: permit real LLM API calls for this test (bypass pytest-no-llm guard).",
    )
    if _global_override():
        return
    _install_subprocess_guard()
    _install_http_guard()


@pytest.fixture(autouse=True)
def _allow_llm_marker_fixture(request: pytest.FixtureRequest):
    global _per_test_override
    if request.node.get_closest_marker("allow_llm"):
        _per_test_override = True
        try:
            yield
        finally:
            _per_test_override = False
    else:
        yield
