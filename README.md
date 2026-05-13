# pytest-no-llm

Runtime pytest plugin that blocks **real LLM API calls** during unit tests.

Companion to the static
[`no-llm-in-tests`](../no-llm-in-tests/) pre-commit hook. Use both:
the static hook catches imports at commit time; this plugin catches dynamic
calls (eval'd code, sub-processes, indirect imports) at test runtime.

## What it blocks

- `subprocess.run(["claude", ...])` / `subprocess.Popen(["claude", ...])`
- HTTP requests to `api.anthropic.com` / `api.openai.com` via `httpx` or `requests`
  (the transport used by `anthropic` and `openai` Python SDKs)

Failures raise `pytest_no_llm.LLMCallBlocked`.

## Install

```bash
pip install git+https://github.com/todoroki-godai/pytest-no-llm
# or for local development
pip install -e /path/to/pytest-no-llm
```

The plugin auto-loads via `pytest11` entry point — no `conftest.py` edits.

## Escape hatches

- Whole run: `ALLOW_LLM_IN_TESTS=1 pytest`
- Single test: `@pytest.mark.allow_llm`

```python
import pytest

@pytest.mark.allow_llm
def test_integration_real_llm():
    # actual LLM call permitted here
    ...
```

## Disable per-project

If the plugin is installed but you want to disable it for one project, add to
`pyproject.toml`:

```toml
[tool.pytest.ini_options]
addopts = "-p no:no_llm"
```
