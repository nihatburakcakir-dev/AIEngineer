"""Create a human-readable preview without promoting candidates to training."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path("Data/IntentTraining")
OLLAMA = "http://127.0.0.1:11434/api/chat"
MODEL = "qwen2.5-coder:14b"


def rows(path: Path, limit: int):
    result = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            result.append(json.loads(line))
            if len(result) >= limit:
                break
    return result


def translate(text: str) -> str:
    body = json.dumps({
        "model": MODEL, "stream": False,
        "options": {"temperature": 0, "num_predict": 900},
        "messages": [
            {"role": "system", "content": "Translate English Unity technical text faithfully into Turkish. Preserve API names, code identifiers, numbers and meaning. Return only the translation."},
            {"role": "user", "content": text[:6000]},
        ],
    }).encode("utf-8")
    with urlopen(Request(OLLAMA, data=body, headers={"Content-Type": "application/json"}), timeout=180) as response:
        return json.load(response)["message"]["content"].strip()


def main() -> None:
    gold = rows(ROOT / "sft" / "gold_train.jsonl", 6)
    qa = rows(ROOT / "candidates" / "stackoverflow_unity_review.jsonl", 4)
    output = [
        "# AI Engineer Unity Veri Seti Önizlemesi",
        "",
        "> Bu dosya inceleme içindir. Stack Overflow kayıtları niyet LoRA eğitimine otomatik eklenmez.",
        "",
        "## Doğrulanmış niyet örnekleri",
    ]
    for index, row in enumerate(gold, 1):
        output.extend([
            "", f"### Niyet örneği {index}", "",
            f"**Kullanıcı:** {row['messages'][1]['content']}", "",
            "**Beklenen JSON:**", "", "```json",
            json.dumps(json.loads(row["messages"][2]["content"]), ensure_ascii=False, indent=2),
            "```",
        ])
    output.extend(["", "## Stack Overflow Unity teknik bilgi adayları"])
    for index, row in enumerate(qa, 1):
        meta = row["metadata"]
        question_tr = translate(row["instruction"])
        answer_tr = translate(row["output"])
        output.extend([
            "", f"### Unity Q&A adayı {index}", "",
            f"- Kaynak: [{meta['question_id']}]({meta['url']})",
            f"- Etiketler: {', '.join(meta['tags'])}",
            f"- Lisans: soru {meta['question_license']}; yanıt {meta['answer_license']}",
            f"- Yazarlar: {meta['question_author']} / {meta['answer_author']}",
            "", "**İngilizce soru:**", "", row["instruction"][:3000],
            "", "**Türkçe çeviri:**", "", question_tr,
            "", "**İngilizce kabul edilmiş yanıt:**", "", row["output"][:5000],
            "", "**Türkçe çeviri:**", "", answer_tr,
        ])
    destination = ROOT / "DATASET_PREVIEW_TR.md"
    destination.write_text("\n".join(output) + "\n", encoding="utf-8")
    print(json.dumps({"path": str(destination), "gold_examples": len(gold), "translated_qa": len(qa)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
