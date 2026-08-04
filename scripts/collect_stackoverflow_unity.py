"""Collect attributed Unity Q&A candidates from the official Stack Exchange API."""

from __future__ import annotations

import argparse
from html import unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API = "https://api.stackexchange.com/2.3"


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def text(self):
        return " ".join(" ".join(self.parts).split())


def plain_html(value: str) -> str:
    parser = TextExtractor()
    parser.feed(unescape(value or ""))
    return parser.text()


def get(path: str, params: dict) -> dict:
    request = Request(
        f"{API}/{path}?{urlencode(params)}",
        headers={"User-Agent": "AIEngineer-UnityDataset/1.0"},
    )
    with urlopen(request, timeout=60) as response:
        data = json.load(response)
    if data.get("backoff"):
        time.sleep(int(data["backoff"]))
    return data


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pages", type=int, default=3)
    parser.add_argument("--page-size", type=int, default=100)
    parser.add_argument("--min-score", type=int, default=2)
    parser.add_argument("--site", default="stackoverflow")
    parser.add_argument("--tag", default="unity-game-engine")
    parser.add_argument("--output", type=Path, default=Path("Data/IntentTraining/candidates/stackoverflow_unity_review.jsonl"))
    args = parser.parse_args()

    questions = []
    for page in range(1, args.pages + 1):
        payload = get("questions", {
            "site": args.site, "tagged": args.tag,
            "sort": "votes", "min": args.min_score, "order": "desc",
            "page": page, "pagesize": args.page_size, "filter": "withbody",
        })
        questions.extend(item for item in payload.get("items", []) if item.get("accepted_answer_id"))
        if not payload.get("has_more"):
            break

    answer_ids = [str(item["accepted_answer_id"]) for item in questions]
    answers = {}
    for start in range(0, len(answer_ids), 100):
        payload = get("answers/" + ";".join(answer_ids[start:start + 100]), {
            "site": args.site, "filter": "withbody", "pagesize": 100,
        })
        answers.update({item["answer_id"]: item for item in payload.get("items", [])})

    args.output.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    with args.output.open("w", encoding="utf-8", newline="\n") as handle:
        for question in questions:
            answer = answers.get(question["accepted_answer_id"])
            if not answer:
                continue
            handle.write(json.dumps({
                "instruction": plain_html(question.get("title", "") + "\n" + question.get("body", "")),
                "output": plain_html(answer.get("body", "")),
                "metadata": {
                    "dataset": f"{args.site} via Stack Exchange API",
                    "question_id": question["question_id"], "answer_id": answer["answer_id"],
                    "url": question.get("link", ""), "tags": question.get("tags", []),
                    "question_license": question.get("content_license", "CC BY-SA"),
                    "answer_license": answer.get("content_license", "CC BY-SA"),
                    "question_author": question.get("owner", {}).get("display_name", "unknown"),
                    "answer_author": answer.get("owner", {}).get("display_name", "unknown"),
                    "review_required": True, "purpose": "unity_error_solution_candidate",
                },
            }, ensure_ascii=False) + "\n")
            written += 1
    print(json.dumps({"questions_with_accepted_answer": written, "output": str(args.output)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
