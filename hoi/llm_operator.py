"""Reproducible local open-source LLM operator (Ollama) for policy evolution on H.

Guarantees scientific reproducibility:
- Fixed local open-weights model (`qwen2.5-coder:7b` on E:\\ollama\\models by default)
- Fixed seed and documented temperature
- Full prompt/response logging into `llm_trace.jsonl`
- Deterministic `--replay` mode that reuses logged traces without calling Ollama
- Bounded syntax repair loop (at most 2 retries) validated strictly by `hoi.grammar.validate`.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from . import grammar
from .qd_archive import EpisodeRecord

DEFAULT_MODEL = "qwen2.5-coder:7b"
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"


class TraceLogger:
    """Append-only JSONL trace of every LLM prompt, raw output, model digest, and seed."""

    def __init__(self, path: str):
        self.path = path
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)

    def append(self, entry: Mapping[str, Any]) -> None:
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(dict(entry), ensure_ascii=False) + "\n")

    @staticmethod
    def load(path: str) -> list[dict[str, Any]]:
        rows = []
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
        return rows


class OllamaClient:
    """Minimal stdlib HTTP client for local Ollama (zero extra dependencies)."""

    def __init__(self, model: str = DEFAULT_MODEL, base_url: str = DEFAULT_OLLAMA_URL, timeout: float = 120.0):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = float(timeout)
        self._digest: str | None = None

    def model_digest(self) -> str:
        if self._digest is not None:
            return self._digest
        req = urllib.request.Request(
            f"{self.base_url}/api/show",
            data=json.dumps({"name": self.model}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=10.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                self._digest = str(data.get("digest") or data.get("details", {}).get("quantization_level") or "unknown")
        except Exception:
            self._digest = "unavailable"
        return self._digest

    def generate(self, prompt: str, *, seed: int = 0, temperature: float = 0.2) -> str:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "seed": int(seed),
                "temperature": float(temperature),
                "num_ctx": 4096,
            },
        }
        req = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return str(data.get("response", ""))


class ReplayClient:
    """Deterministic client replaying recorded `llm_trace.jsonl` responses in order."""

    def __init__(self, trace_path: str):
        self.entries = TraceLogger.load(trace_path)
        self.cursor = 0
        self.model = self.entries[0].get("model", DEFAULT_MODEL) if self.entries else DEFAULT_MODEL
        self._digest = self.entries[0].get("digest", "replay") if self.entries else "replay"

    def model_digest(self) -> str:
        return str(self._digest)

    def generate(self, prompt: str, *, seed: int = 0, temperature: float = 0.2) -> str:
        if self.cursor >= len(self.entries):
            raise RuntimeError(f"Replay trace exhausted after {self.cursor} calls")
        entry = self.entries[self.cursor]
        self.cursor += 1
        return str(entry.get("response", ""))


def extract_json_payload(text: str) -> Any:
    """Extract the first JSON object or array from raw LLM text (handles markdown code fences)."""
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence:
        cleaned = fence.group(1).strip()
    for start_ch, end_ch in (("[", "]"), ("{", "}")):
        i = cleaned.find(start_ch)
        j = cleaned.rfind(end_ch)
        if i != -1 and j > i:
            try:
                return json.loads(cleaned[i:j + 1])
            except json.JSONDecodeError:
                continue
    return json.loads(cleaned)


def build_mutation_prompt(
    parents: Sequence[EpisodeRecord],
    n_candidates: int = 4,
    country: str = "GER",
    extra_hint: str = "",
    include_reports: bool = True,
) -> str:
    """Build a compact, structured prompt for proposing exploit-oriented policy mutations."""
    lines = [
        "You are an algorithmic strategy researcher for Hearts of Iron IV (Athena simulator).",
        f"Propose {n_candidates} diverse, high-leverage candidate policies as a JSON array of PolicyProgram objects.",
        "Focus on: (1) multi-phase synergy via reactive `rules` coupling early preparation to late-game switches,",
        "(2) narrow exploit combinations (early justifications, paradrops, focus ordering, production shifts),",
        "(3) fixing failure modes observed in the parent diagnostics below." if include_reports else "(3) improving the parent scores below.",
        "Output ONLY valid JSON (a JSON list), with no extra prose.",
        "",
        grammar.schema_prompt(country),
        "",
        "Parent elites from the QD archive:",
    ]
    for idx, p in enumerate(parents):
        diag_part = f", diag={p.diagnostics!r}" if (include_reports and p.diagnostics) else ""
        lines.append(
            f"Parent {idx + 1}: score={p.score:.3f}, survived={p.survived}{diag_part}\n"
            f"  program={json.dumps(p.program, ensure_ascii=False)}"
        )
    if extra_hint:
        lines.append("\nAdditional focus: " + extra_hint)
    return "\n".join(lines)


@dataclass
class LLMOperator:
    client: Any
    trace_logger: TraceLogger | None = None
    country: str = "GER"
    temperature: float = 0.25
    max_repairs: int = 2
    include_reports: bool = True

    def propose(
        self,
        parents: Sequence[EpisodeRecord],
        n_candidates: int = 4,
        *,
        seed: int = 0,
        iteration: int = 0,
        extra_hint: str = "",
    ) -> list[grammar.PolicyProgram]:
        """Generate up to `n_candidates` validated PolicyPrograms with bounded syntax repair."""
        prompt = build_mutation_prompt(
            parents,
            n_candidates=n_candidates,
            country=self.country,
            extra_hint=extra_hint,
            include_reports=self.include_reports,
        )
        digest = self.client.model_digest()
        valid_programs: list[grammar.PolicyProgram] = []
        last_errors: list[str] = []

        for attempt in range(self.max_repairs + 1):
            cur_prompt = prompt if attempt == 0 else (
                f"{prompt}\n\nPrevious JSON had validation errors:\n- "
                + "\n- ".join(last_errors[:8])
                + "\nReturn a corrected JSON array only."
            )
            t0 = time.time()
            raw = self.client.generate(cur_prompt, seed=seed + attempt, temperature=self.temperature)
            dt_s = round(time.time() - t0, 3)

            if self.trace_logger is not None:
                self.trace_logger.append({
                    "iteration": iteration,
                    "attempt": attempt,
                    "seed": seed + attempt,
                    "temperature": self.temperature,
                    "model": getattr(self.client, "model", DEFAULT_MODEL),
                    "digest": digest,
                    "elapsed_s": dt_s,
                    "prompt": cur_prompt,
                    "response": raw,
                })

            try:
                parsed = extract_json_payload(raw)
            except Exception as exc:
                last_errors = [f"JSON parse error: {exc}"]
                continue

            items = parsed if isinstance(parsed, list) else [parsed]
            last_errors = []
            for idx, item in enumerate(items):
                errs = grammar.validate(item)
                if not errs:
                    valid_programs.append(grammar.PolicyProgram.from_dict(item))
                else:
                    last_errors.extend(f"item[{idx}]: {e}" for e in errs)
            if len(valid_programs) >= n_candidates or (valid_programs and not last_errors):
                break
        return valid_programs[:n_candidates]
