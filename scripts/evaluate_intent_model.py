"""Measure a local Ollama model against the reviewed intent contract set."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
import time
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Source.Core.Planner.semantic_intent_resolver import PROMPT, SYSTEM
from Source.Core.Knowledge.unity_project_context import UnityProjectContext


DEFAULT_DATASET = Path("Data/IntentTraining/sft/gold_test.jsonl")
DEFAULT_ENDPOINT = "http://127.0.0.1:11434/api/chat"
FIELDS = (
    "action", "domains", "colors", "exclusions", "scope", "temporal",
    "referenceRole", "requiresVisibleResult", "requiresRuntimeWiring",
    "targets", "requestedChanges", "preserve", "successCriteria",
)
LIST_FIELDS = {
    "domains", "colors", "exclusions", "targets", "requestedChanges",
    "preserve", "successCriteria",
}
CORE_FIELDS = (
    "action", "domains", "colors", "exclusions", "scope", "temporal",
    "referenceRole", "requiresVisibleResult", "requiresRuntimeWiring",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--model", default="qwen2.5-coder:14b")
    parser.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    parser.add_argument("--limit", type=int, default=24)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--output", type=Path, default=Path("Data/IntentTraining/evaluations/latest.json"))
    return parser.parse_args()


def load_rows(path: Path, limit: int) -> list[dict]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if limit <= 0 or limit >= len(rows):
        return rows
    # Round-robin by scenario keeps a short pilot representative.
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[row.get("metadata", {}).get("scenario_id", "unknown")].append(row)
    selected = []
    while len(selected) < limit and any(groups.values()):
        for key in sorted(groups):
            if groups[key] and len(selected) < limit:
                selected.append(groups[key].pop(0))
    return selected


def extract_json(value: str) -> dict:
    text = (value or "").strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("response contains no JSON object")
    result = json.loads(text[start:end + 1])
    if not isinstance(result, dict):
        raise ValueError("response JSON is not an object")
    return result


def call_model(endpoint: str, model: str, user_prompt: str, timeout: int) -> tuple[dict, float]:
    folded = user_prompt.casefold()
    has_reference = any(term in folded for term in ("referans", "reference", "görsel"))
    asset_mode = "3d" if "3d" in folded else "2d"
    body = json.dumps({
        "model": model,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0, "num_predict": 900},
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": PROMPT.format(
                prompt=user_prompt, has_reference=has_reference, asset_mode=asset_mode
            )},
        ],
    }).encode("utf-8")
    request = Request(endpoint, data=body, headers={"Content-Type": "application/json"})
    started = time.perf_counter()
    with urlopen(request, timeout=timeout) as response:
        payload = json.load(response)
    return extract_json(payload["message"]["content"]), time.perf_counter() - started


def canonical(value, list_field: bool):
    if list_field:
        if not isinstance(value, list):
            return ()
        return tuple(sorted({str(item).strip().casefold() for item in value if str(item).strip()}))
    if isinstance(value, str):
        return value.strip().casefold()
    return value


def main() -> None:
    args = parse_args()
    rows = load_rows(args.dataset, args.limit)
    correct = Counter()
    language_totals = Counter()
    language_core_exact = Counter()
    failures = []
    latencies = []
    json_valid = 0
    for index, row in enumerate(rows, 1):
        expected = json.loads(row["messages"][2]["content"])
        user_prompt = row.get("metadata", {}).get("raw_prompt") or row["messages"][1]["content"]
        language = row.get("metadata", {}).get("language") or UnityProjectContext.detect_response_language(user_prompt)
        language_totals[language] += 1
        try:
            actual, latency = call_model(args.endpoint, args.model, user_prompt, args.timeout)
            json_valid += 1
            latencies.append(latency)
            mismatches = []
            for field in FIELDS:
                want = canonical(expected.get(field), field in LIST_FIELDS)
                got = canonical(actual.get(field), field in LIST_FIELDS)
                if want == got:
                    correct[field] += 1
                else:
                    mismatches.append({"field": field, "expected": want, "actual": got})
            mismatched_fields = {item["field"] for item in mismatches}
            if not mismatched_fields.intersection(CORE_FIELDS):
                language_core_exact[language] += 1
            if mismatches:
                failures.append({
                    "index": index,
                    "scenario": row.get("metadata", {}).get("scenario_id"),
                    "language": language,
                    "prompt": user_prompt,
                    "mismatches": mismatches,
                })
        except Exception as error:
            failures.append({
                "index": index,
                "scenario": row.get("metadata", {}).get("scenario_id"),
                "language": language,
                "prompt": user_prompt,
                "error": str(error),
            })
        print(json.dumps({"completed": index, "total": len(rows)}, ensure_ascii=False), flush=True)

    total = len(rows)
    report = {
        "schema": "ai-engineer.intent-evaluation/v1",
        "model": args.model,
        "dataset": str(args.dataset),
        "examples": total,
        "json_valid_rate": round(json_valid / total, 4) if total else 0,
        "field_exact_accuracy": {
            field: round(correct[field] / total, 4) if total else 0 for field in FIELDS
        },
        "core_fields": list(CORE_FIELDS),
        "core_exact_accuracy_by_language": {
            language: round(language_core_exact[language] / count, 4)
            for language, count in sorted(language_totals.items())
        },
        "core_exact_rate": round(sum(language_core_exact.values()) / total, 4) if total else 0,
        "all_fields_exact_rate": round((total - len(failures)) / total, 4) if total else 0,
        "average_latency_seconds": round(sum(latencies) / len(latencies), 3) if latencies else None,
        "failures": failures,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "failures"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
