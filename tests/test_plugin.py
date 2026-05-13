"""Tests for pytest-no-llm plugin using pytester."""
from __future__ import annotations

import pytest

pytest_plugins = ["pytester"]


def test_blocks_claude_subprocess(pytester: pytest.Pytester):
    pytester.makepyfile("""
        import subprocess
        def test_calls_claude():
            subprocess.run(["claude", "--help"])
    """)
    result = pytester.runpytest("-q")
    result.assert_outcomes(failed=1)
    assert "LLM call from test detected" in result.stdout.str() + result.stderr.str()


def test_blocks_claude_subprocess_via_absolute_path(pytester: pytest.Pytester):
    pytester.makepyfile("""
        import subprocess
        def test_calls_claude():
            subprocess.run(["/usr/local/bin/claude", "--help"])
    """)
    result = pytester.runpytest("-q")
    result.assert_outcomes(failed=1)


def test_allow_llm_marker_permits_subprocess(pytester: pytest.Pytester):
    pytester.makepyfile("""
        import subprocess
        import pytest

        @pytest.mark.allow_llm
        def test_calls_claude(monkeypatch):
            # Stub the binary so the test doesn't actually call out
            called = {}
            def fake_run(args, *a, **kw):
                called["args"] = args
                class R: returncode = 0
                return R()
            monkeypatch.setattr(subprocess, "run", fake_run)
            subprocess.run(["claude", "--help"])
            assert called["args"][0] == "claude"
    """)
    result = pytester.runpytest("-q")
    result.assert_outcomes(passed=1)


def test_env_override_disables_guard(pytester: pytest.Pytester, monkeypatch):
    monkeypatch.setenv("ALLOW_LLM_IN_TESTS", "1")
    pytester.makepyfile("""
        import subprocess
        def test_calls_claude(monkeypatch):
            monkeypatch.setattr(subprocess, "run", lambda *a, **k: None)
            subprocess.run(["claude", "--help"])
    """)
    result = pytester.runpytest("-q")
    result.assert_outcomes(passed=1)


def test_non_claude_subprocess_unaffected(pytester: pytest.Pytester):
    pytester.makepyfile("""
        import subprocess
        def test_ls():
            r = subprocess.run(["echo", "hi"], capture_output=True)
            assert r.returncode == 0
    """)
    result = pytester.runpytest("-q")
    result.assert_outcomes(passed=1)


def test_blocks_httpx_to_anthropic(pytester: pytest.Pytester):
    pytest.importorskip("httpx")
    pytester.makepyfile("""
        import httpx
        def test_call():
            with httpx.Client() as c:
                c.get("https://api.anthropic.com/v1/messages")
    """)
    result = pytester.runpytest("-q")
    result.assert_outcomes(failed=1)
    assert "LLM HTTP call blocked" in result.stdout.str() + result.stderr.str()


def test_blocks_requests_to_openai(pytester: pytest.Pytester):
    pytest.importorskip("requests")
    pytester.makepyfile("""
        import requests
        def test_call():
            requests.get("https://api.openai.com/v1/models")
    """)
    result = pytester.runpytest("-q")
    result.assert_outcomes(failed=1)


def test_non_llm_http_unaffected(pytester: pytest.Pytester):
    pytest.importorskip("httpx")
    pytester.makepyfile("""
        import httpx
        def test_call(monkeypatch):
            # Don't actually hit the network — patch send to a stub
            def fake_send(self, req, *a, **kw):
                class R:
                    status_code = 200
                    def raise_for_status(self): pass
                return R()
            monkeypatch.setattr(httpx.Client, "send", fake_send)
            with httpx.Client() as c:
                c.send(c.build_request("GET", "https://example.com/"))
    """)
    result = pytester.runpytest("-q")
    result.assert_outcomes(passed=1)
