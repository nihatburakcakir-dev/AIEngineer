"""Evaluate a Hugging Face base model or PEFT adapter on the intent test set."""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import time

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

from evaluate_intent_model import (
    CORE_FIELDS, FIELDS, LIST_FIELDS, PROMPT, SYSTEM, UnityProjectContext,
    canonical, extract_json, load_rows,
)

from Source.Core.Planner.intent_contract import IntentContractResolver
from Source.Core.Planner.semantic_intent_resolver import SemanticIntentResolver


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="Qwen/Qwen2.5-Coder-7B-Instruct")
    parser.add_argument("--adapter", type=Path)
    parser.add_argument("--dataset", type=Path, default=Path("Data/IntentTraining/sft/gold_test.jsonl"))
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--max-new-tokens", type=int, default=768)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--hybrid", action="store_true",
        help="Score the deployed semantic-plus-deterministic merge instead of raw adapter JSON.",
    )
    return parser.parse_args()


def hybrid_result(prompt: str, has_reference: bool, asset_mode: str, model_data: dict) -> dict:
    """Run the same safety merge used by the production resolver."""
    resolver = SemanticIntentResolver(router=None)
    safety = IntentContractResolver.resolve(prompt, has_reference, asset_mode)
    contract = resolver._merge(resolver._from_data(model_data, safety), safety, prompt)
    return {
        "action": contract.action,
        "domains": contract.domains,
        "colors": contract.requested_colors,
        "exclusions": contract.exclusions,
        "scope": contract.scope,
        "temporal": contract.temporal,
        "referenceRole": contract.reference_role,
        "requiresVisibleResult": contract.requires_visible_result,
        "requiresRuntimeWiring": contract.requires_runtime_wiring,
        "targets": contract.targets,
        "requestedChanges": contract.requested_changes,
        "preserve": contract.preserve,
        "successCriteria": contract.success_criteria,
    }


def main() -> None:
    args = parse_args()
    if not torch.cuda.is_available():
        raise SystemExit("CUDA GPU is required for adapter evaluation.")

    tokenizer_source = str(args.adapter) if args.adapter else args.model
    tokenizer = AutoTokenizer.from_pretrained(tokenizer_source, use_fast=True)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token

    quantization = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=torch.bfloat16,
    )
    model = AutoModelForCausalLM.from_pretrained(
        args.model,
        quantization_config=quantization,
        device_map="auto",
        dtype=torch.bfloat16,
    )
    if args.adapter:
        model = PeftModel.from_pretrained(model, str(args.adapter))
    model.eval()

    rows = load_rows(args.dataset, args.limit)
    correct = Counter()
    language_totals = Counter()
    language_core_exact = Counter()
    failures = []
    latencies = []
    json_valid = 0

    for index, row in enumerate(rows, 1):
        prompt = row.get("metadata", {}).get("raw_prompt") or row["messages"][1]["content"]
        expected = json.loads(row["messages"][2]["content"])
        language = row.get("metadata", {}).get("language") or UnityProjectContext.detect_response_language(prompt)
        language_totals[language] += 1
        folded = prompt.casefold()
        has_reference = any(term in folded for term in ("referans", "reference", "görsel", "image"))
        asset_mode = "3d" if "3d" in folded else "2d"
        messages = [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": PROMPT.format(
                prompt=prompt, has_reference=has_reference, asset_mode=asset_mode
            )},
        ]
        try:
            rendered = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            inputs = tokenizer(rendered, return_tensors="pt").to(model.device)
            started = time.perf_counter()
            with torch.inference_mode():
                generated = model.generate(
                    **inputs,
                    max_new_tokens=args.max_new_tokens,
                    do_sample=False,
                    pad_token_id=tokenizer.pad_token_id,
                    eos_token_id=tokenizer.eos_token_id,
                )
            latency = time.perf_counter() - started
            text = tokenizer.decode(generated[0, inputs["input_ids"].shape[1]:], skip_special_tokens=True)
            actual = extract_json(text)
            if args.hybrid:
                actual = hybrid_result(prompt, has_reference, asset_mode, actual)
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
            if not {item["field"] for item in mismatches}.intersection(CORE_FIELDS):
                language_core_exact[language] += 1
            if mismatches:
                failures.append({
                    "index": index,
                    "scenario": row.get("metadata", {}).get("scenario_id"),
                    "language": language,
                    "prompt": prompt,
                    "mismatches": mismatches,
                })
        except Exception as error:
            failures.append({
                "index": index,
                "scenario": row.get("metadata", {}).get("scenario_id"),
                "language": language,
                "prompt": prompt,
                "error": str(error),
            })
        print(json.dumps({"completed": index, "total": len(rows)}, ensure_ascii=False), flush=True)

    total = len(rows)
    report = {
        "schema": "ai-engineer.intent-evaluation/v1",
        "model": args.model,
        "adapter": str(args.adapter) if args.adapter else None,
        "hybrid": args.hybrid,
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
