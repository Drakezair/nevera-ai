"""LoRA fine-tuning of Qwen3-VL on Apple Silicon (PyTorch MPS, transformers, PEFT).

Prompts match production exactly; the target is compact VisionLLM JSON. Only the
language model is adapted and the loss covers the assistant tokens only.

    training/.venv/bin/python training/train_lora.py --model training/data/models/qwen3-vl-4b-instruct
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
from pathlib import Path
from typing import Any

import torch
from peft import LoraConfig, get_peft_model
from PIL import Image
from transformers import AutoProcessor, Qwen3VLForConditionalGeneration

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from app.services.prompts import VISION_SYSTEM, VISION_USER  # noqa: E402

SFT = ROOT / "training" / "data" / "sft"


def load(split: str) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in (SFT / f"{split}.jsonl").read_text(encoding="utf-8").splitlines()
    ]


def encode(processor: Any, row: dict[str, Any]) -> dict[str, torch.Tensor]:
    """Tokenize one example and mask everything except the assistant answer."""
    image = Image.open(SFT / row["image"]).convert("RGB")
    answer = json.dumps(row["target"], ensure_ascii=False, separators=(",", ":"))
    prompt_msgs = [
        {"role": "system", "content": [{"type": "text", "text": VISION_SYSTEM}]},
        {
            "role": "user",
            "content": [{"type": "image"}, {"type": "text", "text": VISION_USER}],
        },
    ]
    prompt = processor.apply_chat_template(
        prompt_msgs, tokenize=False, add_generation_prompt=True
    )
    full = prompt + answer + "<|im_end|>\n"
    enc = processor(text=[full], images=[image], return_tensors="pt")
    n_prompt = processor(text=[prompt], images=[image], return_tensors="pt")[
        "input_ids"
    ].shape[1]
    labels = enc["input_ids"].clone()
    labels[:, :n_prompt] = -100
    enc["labels"] = labels
    return dict(enc)


@torch.no_grad()
def evaluate(
    model: Any, processor: Any, rows: list[dict[str, Any]], device: str
) -> float:
    model.eval()
    losses = []
    for row in rows:
        batch = {k: v.to(device) for k, v in encode(processor, row).items()}
        losses.append(model(**batch).loss.item())
    model.train()
    return sum(losses) / len(losses)


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--model", required=True, help="Base model HF weights folder"
    )
    ap.add_argument("--out", type=Path, default=ROOT / "training" / "runs" / "lora")
    ap.add_argument("--epochs", type=float, default=2.0)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--alpha", type=int, default=32)
    ap.add_argument("--grad-accum", type=int, default=8)
    ap.add_argument(
        "--max-pixels",
        type=int,
        default=768 * 768,
        help="Max image pixels",
    )
    ap.add_argument(
        "--max-steps", type=int, default=0, help="Stop early (smoke test)"
    )
    ap.add_argument(
        "--eval-every", type=int, default=25, help="Optimizer steps between evals"
    )
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    torch.manual_seed(args.seed)
    random.seed(args.seed)
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    args.out.mkdir(parents=True, exist_ok=True)

    processor = AutoProcessor.from_pretrained(args.model)
    processor.image_processor.max_pixels = args.max_pixels
    if hasattr(processor.image_processor, "size") and isinstance(
        processor.image_processor.size, dict
    ):
        processor.image_processor.size["longest_edge"] = args.max_pixels
    model = Qwen3VLForConditionalGeneration.from_pretrained(
        args.model, dtype=torch.bfloat16
    ).to(device)
    model.gradient_checkpointing_enable(
        gradient_checkpointing_kwargs={"use_reentrant": False}
    )
    model.enable_input_require_grads()
    model.config.use_cache = False

    lora = LoraConfig(
        r=args.rank,
        lora_alpha=args.alpha,
        lora_dropout=0.05,
        bias="none",
        # Language model only; the vision encoder stays frozen.
        target_modules=r".*language_model.*\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)",
        task_type="CAUSAL_LM",
    )
    model = get_peft_model(model, lora)
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    total = sum(p.numel() for p in model.parameters())
    print(
        f"→ trainable params: {trainable / 1e6:.1f} M of {total / 1e9:.2f} B ({100 * trainable / total:.2f} %)",
        file=sys.stderr,
    )

    train, val = load("train"), load("val")
    steps_per_epoch = math.ceil(len(train) / args.grad_accum)
    total_steps = args.max_steps or math.ceil(steps_per_epoch * args.epochs)
    opt = torch.optim.AdamW(
        [p for p in model.parameters() if p.requires_grad], lr=args.lr, weight_decay=0.0
    )
    warmup = max(1, int(0.05 * total_steps))

    def lr_at(step: int) -> float:
        if step < warmup:
            return args.lr * (step + 1) / warmup
        progress = (step - warmup) / max(1, total_steps - warmup)
        return args.lr * 0.5 * (1 + math.cos(math.pi * progress))

    log_path = args.out / "log.jsonl"
    log = log_path.open("w", encoding="utf-8")
    base_val = evaluate(model, processor, val, device)
    print(
        f"→ initial val loss: {base_val:.4f} · {len(train)} train / {len(val)} val · {total_steps} steps",
        file=sys.stderr,
    )
    log.write(json.dumps({"step": 0, "val_loss": round(base_val, 4)}) + "\n")
    log.flush()

    model.train()
    step, micro, running, t0 = 0, 0, 0.0, time.time()
    best = base_val
    order: list[int] = []
    while step < total_steps:
        if not order:
            order = list(range(len(train)))
            random.shuffle(order)
        row = train[order.pop()]
        batch = {k: v.to(device) for k, v in encode(processor, row).items()}
        loss = model(**batch).loss / args.grad_accum
        loss.backward()
        running += loss.item()
        micro += 1
        if micro % args.grad_accum:
            continue
        for g in opt.param_groups:
            g["lr"] = lr_at(step)
        torch.nn.utils.clip_grad_norm_(
            [p for p in model.parameters() if p.requires_grad], 1.0
        )
        opt.step()
        opt.zero_grad(set_to_none=True)
        step += 1
        entry: dict[str, Any] = {
            "step": step,
            "train_loss": round(running, 4),
            "lr": lr_at(step - 1),
            "elapsed_s": round(time.time() - t0),
        }
        running = 0.0
        if step % args.eval_every == 0 or step == total_steps:
            v = evaluate(model, processor, val, device)
            entry["val_loss"] = round(v, 4)
            if v < best:
                best = v
                model.save_pretrained(args.out / "adapter")
                entry["saved"] = True
        log.write(json.dumps(entry) + "\n")
        log.flush()
        eta = (time.time() - t0) / step * (total_steps - step)
        print(
            f"  step {step}/{total_steps} loss={entry['train_loss']:.4f}"
            f"{' val=' + str(entry['val_loss']) if 'val_loss' in entry else ''} · ETA {eta / 60:.0f} min",
            file=sys.stderr,
        )

    if not (args.out / "adapter").exists():
        model.save_pretrained(args.out / "adapter")
    summary = {
        "base_model": args.model,
        "train": len(train),
        "val": len(val),
        "steps": total_steps,
        "epochs": args.epochs,
        "lr": args.lr,
        "rank": args.rank,
        "alpha": args.alpha,
        "grad_accum": args.grad_accum,
        "max_pixels": args.max_pixels,
        "val_loss_start": round(base_val, 4),
        "val_loss_best": round(best, 4),
        "minutes": round((time.time() - t0) / 60, 1),
        "trainable_params": trainable,
        "device": device,
    }
    (args.out / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"✓ adapter at {args.out / 'adapter'} · val {base_val:.4f} → {best:.4f}",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
