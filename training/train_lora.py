"""LoRA fine-tuning of Qwen3-VL on CUDA (Kaggle, Colab) or Apple Silicon (MPS).

Prompts match production exactly; the target is compact VisionLLM JSON. Only the
language model is adapted and the loss covers the assistant tokens only.

    python training/train_lora.py --model Qwen/Qwen3-VL-4B-Instruct --data hf:luisandrademe/nevera-ingredients
    python training/train_lora.py --model training/data/models/qwen3-vl-4b-instruct
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
from contextlib import nullcontext
from pathlib import Path
from typing import Any

import torch
from peft import LoraConfig, get_peft_model
from PIL import Image
from transformers import AutoProcessor, Qwen3VLForConditionalGeneration

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from app.services.prompts import VISION_SYSTEM, VISION_USER

LOCAL_SFT = ROOT / "training" / "data" / "sft"

Example = tuple[Image.Image, str]


def load_local(directory: Path, split: str) -> list[Example]:
    rows = []
    for line in (directory / f"{split}.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        image = Image.open(directory / row["image"]).convert("RGB")
        rows.append(
            (
                image,
                json.dumps(row["target"], ensure_ascii=False, separators=(",", ":")),
            )
        )
    return rows


def load_hub(repo: str, split: str) -> list[Example]:
    from datasets import load_dataset

    ds = load_dataset(repo, "sft", split=split)
    return [(row["image"].convert("RGB"), row["target"]) for row in ds]


def load_data(data: str) -> tuple[list[Example], list[Example]]:
    if data.startswith("hf:"):
        repo = data[3:]
        return load_hub(repo, "train"), load_hub(repo, "validation")
    return load_local(Path(data), "train"), load_local(Path(data), "val")


def encode(processor: Any, example: Example) -> dict[str, torch.Tensor]:
    """Tokenize one example and mask everything except the assistant answer."""
    image, answer = example
    messages = [
        {"role": "system", "content": [{"type": "text", "text": VISION_SYSTEM}]},
        {
            "role": "user",
            "content": [{"type": "image"}, {"type": "text", "text": VISION_USER}],
        },
    ]
    prompt = processor.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )
    enc = processor(
        text=[prompt + answer + "<|im_end|>\n"], images=[image], return_tensors="pt"
    )
    n_prompt = processor(text=[prompt], images=[image], return_tensors="pt")[
        "input_ids"
    ].shape[1]
    labels = enc["input_ids"].clone()
    labels[:, :n_prompt] = -100
    enc["labels"] = labels
    return dict(enc)


def pick_device() -> tuple[str, torch.dtype]:
    if torch.cuda.is_available():
        return (
            "cuda",
            # T4 reports bf16 support but only emulates it.
            torch.bfloat16
            if torch.cuda.get_device_capability()[0] >= 8
            else torch.float16,
        )
    if torch.backends.mps.is_available():
        return "mps", torch.bfloat16
    return "cpu", torch.float32


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--model", required=True, help="HF model id or local folder")
    ap.add_argument(
        "--data", default=str(LOCAL_SFT), help="Local SFT folder or hf:<dataset repo>"
    )
    ap.add_argument("--out", type=Path, default=ROOT / "training" / "runs" / "lora")
    ap.add_argument("--epochs", type=float, default=2.0)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--alpha", type=int, default=32)
    ap.add_argument("--grad-accum", type=int, default=8)
    ap.add_argument("--max-pixels", type=int, default=768 * 768)
    ap.add_argument("--max-steps", type=int, default=0, help="Stop early (smoke test)")
    ap.add_argument(
        "--eval-every", type=int, default=25, help="Optimizer steps between evals"
    )
    ap.add_argument(
        "--max-val", type=int, default=0, help="Use only the first N validation rows"
    )
    ap.add_argument("--load-4bit", action="store_true", help="QLoRA, CUDA only")
    ap.add_argument("--push-to-hub", help="Model repo for the best adapter")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    torch.manual_seed(args.seed)
    random.seed(args.seed)
    device, dtype = pick_device()
    args.out.mkdir(parents=True, exist_ok=True)

    processor = AutoProcessor.from_pretrained(args.model)
    processor.image_processor.max_pixels = args.max_pixels
    if isinstance(getattr(processor.image_processor, "size", None), dict):
        processor.image_processor.size["longest_edge"] = args.max_pixels

    load_kwargs: dict[str, Any] = {"dtype": dtype}
    if args.load_4bit:
        from transformers import BitsAndBytesConfig

        load_kwargs["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=dtype
        )
        load_kwargs["device_map"] = {"": 0}
    model = Qwen3VLForConditionalGeneration.from_pretrained(args.model, **load_kwargs)
    if not args.load_4bit:
        model = model.to(device)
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
    params = [p for p in model.parameters() if p.requires_grad]
    trainable = sum(p.numel() for p in params)
    total = sum(p.numel() for p in model.parameters())
    print(
        f"→ {device} {dtype} · trainable {trainable / 1e6:.1f} M of {total / 1e9:.2f} B",
        file=sys.stderr,
    )

    fp16 = dtype == torch.float16
    scaler = torch.amp.GradScaler("cuda") if fp16 else None
    if fp16:
        # GradScaler cannot unscale fp16 gradients; keep LoRA weights in fp32.
        for p in params:
            p.data = p.data.float()

    def autocast() -> Any:
        return torch.autocast("cuda", dtype=torch.float16) if fp16 else nullcontext()

    @torch.no_grad()
    def evaluate(rows: list[Example]) -> float:
        model.eval()
        losses = []
        for ex in rows:
            batch = {k: v.to(device) for k, v in encode(processor, ex).items()}
            with autocast():
                losses.append(model(**batch).loss.item())
        model.train()
        return sum(losses) / len(losses)

    train, val = load_data(args.data)
    if args.max_val:
        val = val[: args.max_val]
    total_steps = args.max_steps or math.ceil(
        math.ceil(len(train) / args.grad_accum) * args.epochs
    )
    opt = torch.optim.AdamW(params, lr=args.lr, weight_decay=0.0)
    warmup = max(1, int(0.05 * total_steps))

    def lr_at(step: int) -> float:
        if step < warmup:
            return args.lr * (step + 1) / warmup
        progress = (step - warmup) / max(1, total_steps - warmup)
        return args.lr * 0.5 * (1 + math.cos(math.pi * progress))

    log = (args.out / "log.jsonl").open("w", encoding="utf-8")
    base_val = evaluate(val)
    print(
        f"→ initial val loss {base_val:.4f} · {len(train)} train / {len(val)} val · {total_steps} steps",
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
        batch = {
            k: v.to(device) for k, v in encode(processor, train[order.pop()]).items()
        }
        with autocast():
            loss = model(**batch).loss / args.grad_accum
        (scaler.scale(loss) if scaler else loss).backward()
        running += loss.item()
        micro += 1
        if micro % args.grad_accum:
            continue
        for g in opt.param_groups:
            g["lr"] = lr_at(step)
        if scaler:
            scaler.unscale_(opt)
        torch.nn.utils.clip_grad_norm_(params, 1.0)
        if scaler:
            scaler.step(opt)
            scaler.update()
        else:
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
            v = evaluate(val)
            entry["val_loss"] = round(v, 4)
            if v < best:
                best = v
                model.save_pretrained(args.out / "adapter")
                entry["saved"] = True
        log.write(json.dumps(entry) + "\n")
        log.flush()
        eta = (time.time() - t0) / step * (total_steps - step)
        val_txt = f" val={entry['val_loss']}" if "val_loss" in entry else ""
        print(
            f"  step {step}/{total_steps} loss={entry['train_loss']:.4f}{val_txt} · ETA {eta / 60:.0f} min",
            file=sys.stderr,
        )
    log.close()

    if not (args.out / "adapter").exists():
        model.save_pretrained(args.out / "adapter")
    summary = {
        "base_model": args.model,
        "data": args.data,
        "train": len(train),
        "val": len(val),
        "steps": total_steps,
        "epochs": args.epochs,
        "lr": args.lr,
        "rank": args.rank,
        "alpha": args.alpha,
        "grad_accum": args.grad_accum,
        "max_pixels": args.max_pixels,
        "load_4bit": args.load_4bit,
        "val_loss_start": round(base_val, 4),
        "val_loss_best": round(best, 4),
        "minutes": round((time.time() - t0) / 60, 1),
        "trainable_params": trainable,
        "device": torch.cuda.get_device_name(0) if device == "cuda" else device,
    }
    (args.out / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"✓ adapter at {args.out / 'adapter'} · val {base_val:.4f} → {best:.4f}",
        file=sys.stderr,
    )

    if args.push_to_hub:
        from huggingface_hub import HfApi

        api = HfApi()
        api.create_repo(args.push_to_hub, exist_ok=True)
        api.upload_folder(
            repo_id=args.push_to_hub,
            folder_path=args.out / "adapter",
            commit_message="Upload LoRA adapter",
        )
        for name in ("log.jsonl", "summary.json"):
            api.upload_file(
                repo_id=args.push_to_hub,
                path_or_fileobj=args.out / name,
                path_in_repo=f"training/{name}",
            )
        print(f"✓ pushed to https://huggingface.co/{args.push_to_hub}", file=sys.stderr)


if __name__ == "__main__":
    main()
