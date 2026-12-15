"""Fast unit tests for `hoi.llm_operator` (JSON extraction, syntax repair, trace & replay)."""
from __future__ import annotations

import json

from hoi import grammar
from hoi.llm_operator import LLMOperator, ReplayClient, TraceLogger, build_mutation_prompt, extract_json_payload
from hoi.qd_archive import EpisodeRecord


def test_prompt_respects_include_reports_flag():
    parent = EpisodeRecord(
        program=grammar.default_program().to_dict(),
        score=0.42,
        survived=False,
        diagnostics="end=1942-05-01; ger_cap=1942-05-01; eq_deficit=0.45",
    )
    with_rep = build_mutation_prompt([parent], include_reports=True)
    no_rep = build_mutation_prompt([parent], include_reports=False)
    assert "eq_deficit=0.45" in with_rep
    assert "eq_deficit=0.45" not in no_rep


class _RepairMockClient:
    model = "qwen2.5-coder:7b"

    def __init__(self):
        self.calls = 0

    def model_digest(self):
        return "mock-digest-123"

    def generate(self, prompt, *, seed=0, temperature=0.2):
        self.calls += 1
        if self.calls == 1:
            # First attempt returns an invalid choice to trigger bounded syntax repair
            return '```json\n[{"name": "bad", "base": {"air_share": 9.9}}]\n```'
        prog = grammar.default_program()
        prog.name = "repaired_para"
        prog.base["use_paradrops"] = True
        prog.base["paradrop_share"] = 0.10
        return json.dumps([prog.to_dict()])


def test_extract_json_payload_handles_fences():
    raw = "Here you go:\n```json\n[{\"name\": \"x\"}]\n```"
    assert extract_json_payload(raw) == [{"name": "x"}]


def test_operator_repair_trace_and_deterministic_replay(tmp_path):
    trace_file = tmp_path / "llm_trace.jsonl"
    logger = TraceLogger(str(trace_file))
    client = _RepairMockClient()
    op = LLMOperator(client=client, trace_logger=logger)

    parent = EpisodeRecord(program=grammar.default_program().to_dict(), score=0.4, survived=True)
    progs = op.propose([parent], n_candidates=1, seed=7, iteration=1)
    assert len(progs) == 1
    assert progs[0].name == "repaired_para"
    assert client.calls == 2

    # Replay must reproduce exact output without touching Ollama
    replay_op = LLMOperator(client=ReplayClient(str(trace_file)))
    replayed = replay_op.propose([parent], n_candidates=1, seed=7, iteration=1)
    assert len(replayed) == 1
    assert replayed[0].to_dict() == progs[0].to_dict()
