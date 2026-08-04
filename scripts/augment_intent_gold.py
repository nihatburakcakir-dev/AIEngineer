"""Generate Turkish/English intent paraphrases and reject semantic drift."""

from __future__ import annotations

import json
from pathlib import Path
import re
import sys
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.build_intent_sft_dataset import ROOT, SCENARIOS, contract_for, example, normalise


OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
MODEL = "qwen2.5-coder:14b"
COUNT_PER_SCENARIO = 20


def ask_paraphrases(scenario: dict) -> list[str]:
    seeds = "\n".join(f"- {item}" for item in scenario["prompts"])
    prompt = f"""Create {COUNT_PER_SCENARIO} diverse, natural user requests for the same Unity intent.
Use mostly Turkish, with a few Turkish-English mixed requests like real developers write.
Every request must preserve all targets, negations, exclusions, colours, scope and timing in the examples.
Do not add any new requirement. Do not explain. Return a JSON array of strings only.

EXAMPLES:\n{seeds}"""
    body = json.dumps({
        "model": MODEL,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.65, "num_predict": 2600},
        "messages": [
            {"role": "system", "content": "You create faithful intent-preserving paraphrases. Output JSON only."},
            {"role": "user", "content": prompt},
        ],
    }).encode("utf-8")
    request = Request(OLLAMA_URL, data=body, headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=300) as response:
        result = json.load(response)
    data = json.loads(result["message"]["content"])
    if isinstance(data, dict):
        data = data.get("paraphrases") or data.get("items") or data.get("requests") or []
    return [str(item).strip() for item in data if str(item).strip()] if isinstance(data, list) else []


def signature(intent: dict) -> tuple:
    return (
        intent["action"], tuple(sorted(intent["domains"])),
        tuple(sorted(intent["requested_colors"])), tuple(sorted(intent["exclusions"])),
        intent["scope"], intent["temporal"], intent["requires_runtime_wiring"],
    )


def numeric_literals(value: str) -> tuple[str, ...]:
    return tuple(sorted(re.findall(r"(?<!\w)\d+(?:[.,]\d+)?(?!\w)", value)))


def main() -> None:
    output = ROOT / "sft" / "synthetic_review_queue.jsonl"
    rejected_path = ROOT / "sft" / "synthetic_rejected.jsonl"
    accepted, rejected = [], []
    seen = {normalise(prompt) for scenario in SCENARIOS for prompt in scenario["prompts"]}

    for scenario in SCENARIOS:
        expected = signature(contract_for(scenario["prompts"][0], scenario))
        expected_numbers = numeric_literals(scenario["prompts"][0])
        for prompt in ask_paraphrases(scenario):
            key = normalise(prompt)
            if key in seen or len(prompt) < 12 or len(prompt) > 600:
                continue
            seen.add(key)
            intent = contract_for(prompt, scenario)
            row = example(prompt, intent, {
                "quality": "synthetic_validated_candidate",
                "scenario_id": scenario["id"],
                "generator": MODEL,
                "license": "project-authored-synthetic",
                "requires_human_review": True,
            })
            actual_numbers = numeric_literals(prompt)
            if signature(intent) == expected and actual_numbers == expected_numbers:
                accepted.append(row)
            else:
                rejected.append({
                    "prompt": prompt, "scenario_id": scenario["id"],
                    "expected_signature": expected, "actual_signature": signature(intent),
                    "expected_numbers": expected_numbers, "actual_numbers": actual_numbers,
                })

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="\n") as handle:
        for row in accepted:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    with rejected_path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rejected:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(json.dumps({"accepted": len(accepted), "rejected": len(rejected)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
