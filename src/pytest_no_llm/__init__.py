"""pytest-no-llm: runtime guard that blocks LLM API calls during tests.

Catches:
- subprocess invocations of the `claude` CLI
- HTTP calls (via httpx / requests) to api.anthropic.com or api.openai.com

Escape hatches:
- Env var: ALLOW_LLM_IN_TESTS=1
- Per-test marker: @pytest.mark.allow_llm
"""
from .plugin import LLMCallBlocked

__all__ = ["LLMCallBlocked"]
__version__ = "0.1.0"
