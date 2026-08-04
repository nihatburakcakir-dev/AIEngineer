"""Create a resumable bilingual Unity Q&A review corpus with local Ollama."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("inputs", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, default=Path("Data/IntentTraining/candidates/unity_qa_bilingual_review.jsonl"))
    parser.add_argument("--model", default="qwen2.5-coder:14b")
    parser.add_argument("--limit", type=int, default=300)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--max-source-chars", type=int, default=5000)
    return parser.parse_args()


def translate_pair(model: str, instruction: str, output: str, timeout: int) -> dict:
    prompt = (
        "Translate this Unity technical Q&A faithfully into Turkish. Preserve all Unity API names, "
        "C# identifiers, paths, code, numbers and technical meaning. Do not solve or summarize it. "
        "Return JSON only: {\"instruction_tr\":\"...\",\"output_tr\":\"...\"}.\n\n"
        f"QUESTION:\n{instruction}\n\nACCEPTED ANSWER:\n{output}"
    )
    body = json.dumps({
        "model": model, "stream": False, "format": "json",
        "options": {"temperature": 0, "num_predict": 1400},
        "messages": [
            {"role": "system", "content": "You are a precise English-to-Turkish Unity technical translator. Return JSON only."},
            {"role": "user", "content": prompt},
        ],
    }).encode("utf-8")
    request = Request("http://127.0.0.1:11434/api/chat", data=body, headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=timeout) as response:
        content = json.load(response)["message"]["content"]
    translated = json.loads(content)
    if not isinstance(translated, dict) or not translated.get("instruction_tr") or not translated.get("output_tr"):
        raise ValueError("translation response is missing required fields")
    return translated


def main() -> None:
    args = parse_args()
    existing = {}
    if args.output.exists():
        for line in args.output.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                key = f"{row['metadata'].get('dataset', 'unknown')}:{row['metadata']['question_id']}"
                existing[key] = row

    candidates = []
    seen = set(existing)
    for path in args.inputs:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            key = f"{row['metadata'].get('dataset', 'unknown')}:{row['metadata']['question_id']}"
            if key not in seen:
                candidates.append(row)
                seen.add(key)

    candidates = [
        row for row in candidates
        if len(row["instruction"]) + len(row["output"]) <= args.max_source_chars
    ]
    candidates.sort(key=lambda row: len(row["instruction"]) + len(row["output"]))
    completed, failed = 0, []
    for row in candidates[:args.limit]:
        key = f"{row['metadata'].get('dataset', 'unknown')}:{row['metadata']['question_id']}"
        try:
            translated = translate_pair(args.model, row["instruction"], row["output"], args.timeout)
            bilingual = dict(row)
            bilingual.update(translated)
            bilingual["metadata"] = dict(row["metadata"], translation_model=args.model, translation_review_required=True)
            existing[key] = bilingual
            completed += 1
        except Exception as error:
            failed.append({"question_id": key, "error": str(error)[:300]})
        if (completed + len(failed)) % 10 == 0:
            print(json.dumps({"translated": completed, "failed": len(failed)}, ensure_ascii=False), flush=True)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as handle:
        for key in sorted(existing):
            handle.write(json.dumps(existing[key], ensure_ascii=False) + "\n")
    report = {"total_bilingual": len(existing), "translated_now": completed, "failed": failed, "output": str(args.output)}
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
