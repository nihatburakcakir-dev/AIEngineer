"""Train a small QLoRA adapter for AI Engineer intent extraction."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="Qwen/Qwen2.5-Coder-7B-Instruct")
    parser.add_argument("--train", type=Path, default=Path("Data/IntentTraining/sft/gold_train.jsonl"))
    parser.add_argument("--validation", type=Path, default=Path("Data/IntentTraining/sft/gold_validation.jsonl"))
    parser.add_argument("--output", type=Path, default=Path("Models/IntentLoRA/qwen2.5-coder-7b-intent"))
    parser.add_argument("--epochs", type=float, default=3.0)
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--gradient-accumulation", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=1e-4)
    parser.add_argument("--max-length", type=int, default=1536)
    parser.add_argument("--max-steps", type=int, default=-1)
    parser.add_argument("--max-train-examples", type=int, default=0)
    parser.add_argument("--max-validation-examples", type=int, default=0)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    args = parse_args()
    train_rows, validation_rows = read_jsonl(args.train), read_jsonl(args.validation)
    if args.max_train_examples > 0:
        train_rows = train_rows[:args.max_train_examples]
    if args.max_validation_examples > 0:
        validation_rows = validation_rows[:args.max_validation_examples]
    if not train_rows or not validation_rows:
        raise SystemExit("Gold train and validation sets must not be empty.")
    summary = {
        "model": args.model,
        "train_examples": len(train_rows),
        "validation_examples": len(validation_rows),
        "output": str(args.output),
        "epochs": args.epochs,
        "effective_batch_size": args.batch_size * args.gradient_accumulation,
        "max_length": args.max_length,
        "max_steps": args.max_steps,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if args.dry_run:
        return

    import torch
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from torch.utils.data import Dataset
    from transformers import (
        AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig,
        DataCollatorForSeq2Seq, Trainer, TrainingArguments,
    )

    if not torch.cuda.is_available():
        raise SystemExit("CUDA GPU is required for this QLoRA profile.")

    tokenizer = AutoTokenizer.from_pretrained(args.model, use_fast=True)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token

    class IntentDataset(Dataset):
        def __init__(self, rows):
            self.items = []
            for row in rows:
                messages = row["messages"]
                prefix = tokenizer.apply_chat_template(
                    messages[:2], tokenize=False, add_generation_prompt=True
                )
                full = tokenizer.apply_chat_template(
                    messages, tokenize=False, add_generation_prompt=False
                )
                encoded = tokenizer(full, truncation=True, max_length=args.max_length)
                prefix_ids = tokenizer(prefix, truncation=True, max_length=args.max_length)["input_ids"]
                labels = list(encoded["input_ids"])
                labels[:min(len(prefix_ids), len(labels))] = [-100] * min(len(prefix_ids), len(labels))
                encoded["labels"] = labels
                self.items.append(encoded)

        def __len__(self):
            return len(self.items)

        def __getitem__(self, index):
            return self.items[index]

    quantization = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=torch.bfloat16,
    )
    model = AutoModelForCausalLM.from_pretrained(
        args.model, quantization_config=quantization, device_map="auto",
        torch_dtype=torch.bfloat16,
    )
    model = prepare_model_for_kbit_training(model)
    model = get_peft_model(model, LoraConfig(
        r=16, lora_alpha=32, lora_dropout=0.05, bias="none",
        task_type="CAUSAL_LM", target_modules="all-linear",
    ))
    model.print_trainable_parameters()
    model.config.use_cache = False

    training_args = TrainingArguments(
        output_dir=str(args.output),
        num_train_epochs=args.epochs,
        max_steps=args.max_steps,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=args.batch_size,
        gradient_accumulation_steps=args.gradient_accumulation,
        learning_rate=args.learning_rate,
        warmup_ratio=0.08,
        lr_scheduler_type="cosine",
        bf16=True,
        gradient_checkpointing=True,
        logging_steps=5,
        eval_strategy="epoch",
        save_strategy="epoch",
        save_total_limit=2,
        load_best_model_at_end=True,
        metric_for_best_model="eval_loss",
        greater_is_better=False,
        report_to="none",
        remove_unused_columns=False,
        seed=42,
    )
    collator = DataCollatorForSeq2Seq(
        tokenizer=tokenizer, padding=True, label_pad_token_id=-100,
        pad_to_multiple_of=8, return_tensors="pt",
    )
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=IntentDataset(train_rows),
        eval_dataset=IntentDataset(validation_rows),
        data_collator=collator,
    )
    trainer.train()
    trainer.save_model(str(args.output / "best_adapter"))
    tokenizer.save_pretrained(str(args.output / "best_adapter"))


if __name__ == "__main__":
    main()
