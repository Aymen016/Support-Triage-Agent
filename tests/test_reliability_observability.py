import json
import logging

import pytest

from agent.llm_client import FakeLLMClient, LLMResponse
from agent.loop import run_agent_loop
from agent.observability import JsonFormatter, MeteredLLM, estimate_cost_usd, log_event, request_id_var
from agent.orchestrator import Orchestrator, ScriptedOrchestrator
from ingest.fixture_loader import load_fixtures


@pytest.fixture(autouse=True)
def _isolate_sheet_log(tmp_path, monkeypatch):
    monkeypatch.setattr("agent.tools.sheets.LOCAL_LOG_PATH", tmp_path / "sheet_log.csv")


class _OrchestratorDown(Orchestrator):
    def next_turn(self, messages, tools):
        raise ConnectionError("api.anthropic.com unreachable")


class _LLMDown(FakeLLMClient):
    def complete_json(self, system, user, max_tokens=1024):
        raise TimeoutError("request timed out")


class _CountingLLM(FakeLLMClient):
    def complete_json(self, system, user, max_tokens=1024):
        base = super().complete_json(system, user, max_tokens)
        return LLMResponse(text=base.text, input_tokens=100, output_tokens=40, latency_ms=1.0)


class _MeteredScripted(ScriptedOrchestrator):
    """Scripted orchestrator that reports token usage for each of its turns."""

    def next_turn(self, messages, tools):
        turn = super().next_turn(messages, tools)
        turn.input_tokens, turn.output_tokens = 10, 5
        return turn


# --- graceful degradation -------------------------------------------------------

def test_orchestrator_outage_escalates_instead_of_crashing():
    result = run_agent_loop(load_fixtures()[0], _OrchestratorDown(), FakeLLMClient())
    assert result.status == "escalated"
    assert result.draft is None
    reasons = [s.arguments.get("reason", "") for s in result.steps if s.tool_called == "escalate_to_human"]
    assert any("orchestrator unavailable" in r for r in reasons)


def test_tool_llm_outage_ends_in_escalation_not_a_crash():
    result = run_agent_loop(load_fixtures()[0], ScriptedOrchestrator(), _LLMDown())
    assert result.status == "escalated"
    assert any(s.is_error for s in result.steps)


# --- token metering ---------------------------------------------------------------

def test_metered_llm_counts_tokens():
    llm = MeteredLLM(_CountingLLM())
    llm.complete_json("system", "user")
    llm.complete_json("system", "user")
    assert (llm.calls, llm.input_tokens, llm.output_tokens) == (2, 200, 80)


def test_step_tokens_sum_to_run_total():
    result = run_agent_loop(load_fixtures()[15], _MeteredScripted(), _CountingLLM())
    assert result.status == "drafted"
    turns = len(result.steps)  # scripted: one orchestrator turn per step
    llm_calls = sum(1 for s in result.steps if s.tool_called in ("classify_email", "extract_customer_info", "draft_reply"))
    assert sum(s.input_tokens for s in result.steps) == turns * 10 + llm_calls * 100
    assert sum(s.output_tokens for s in result.steps) == turns * 5 + llm_calls * 40


# --- logs and request ids -----------------------------------------------------------

def test_json_formatter_includes_request_id_and_fields():
    record = logging.LogRecord("triage", logging.INFO, __file__, 1, "agent_step", (), None)
    record.fields = {"tool": "classify_email", "latency_ms": 12.5}
    token = request_id_var.set("req123")
    try:
        line = json.loads(JsonFormatter().format(record))
    finally:
        request_id_var.reset(token)
    assert line["event"] == "agent_step"
    assert line["request_id"] == "req123"
    assert line["tool"] == "classify_email"
    assert line["latency_ms"] == 12.5


def test_a_run_logs_each_step_and_a_summary(caplog):
    with caplog.at_level(logging.INFO, logger="triage"):
        run_agent_loop(load_fixtures()[15], ScriptedOrchestrator(), _CountingLLM())
    events = [r.getMessage() for r in caplog.records]
    assert events.count("agent_run") == 1
    assert events.count("agent_step") >= 3
    summary = next(r for r in caplog.records if r.getMessage() == "agent_run")
    assert summary.fields["status"] == "drafted"
    assert summary.fields["input_tokens"] > 0


def test_cost_is_only_reported_when_prices_are_configured(monkeypatch):
    monkeypatch.delenv("LLM_PRICE_INPUT_PER_MTOK", raising=False)
    monkeypatch.delenv("LLM_PRICE_OUTPUT_PER_MTOK", raising=False)
    assert estimate_cost_usd(1_000_000, 1_000_000) is None
    monkeypatch.setenv("LLM_PRICE_INPUT_PER_MTOK", "2")
    monkeypatch.setenv("LLM_PRICE_OUTPUT_PER_MTOK", "10")
    assert estimate_cost_usd(1_000_000, 500_000) == 7.0
