"""CLI refuses to run without an API key, with a clear message."""
import pytest

from triage import cli


def test_cli_requires_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(SystemExit, match="ANTHROPIC_API_KEY"):
        cli.main(["run"])


def test_agent_empty_output_is_a_clear_error(settings, monkeypatch):
    from triage.agents import AgnoClassifier

    class Out:
        content = ""

    c = AgnoClassifier(settings)
    monkeypatch.setattr(c.agent, "run", lambda *a, **k: Out())
    with pytest.raises(RuntimeError, match="no structured output"):
        c.classify("s", "t")
