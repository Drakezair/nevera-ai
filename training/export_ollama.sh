#!/usr/bin/env bash
# Merge a LoRA adapter, convert to GGUF (text + vision projector) and create an Ollama model.
# Ollama 0.40 on macOS cannot run Qwen3-VL imported from safetensors, so this mirrors the
# official model: two GGUF files plus RENDERER/PARSER qwen3-vl-instruct.
#
#   training/export_ollama.sh <base_hf_dir|hf id> <adapter|-> <ollama_name> [quant]
#
# LLAMA, PY and WORK override the llama.cpp checkout, Python and output folder.
# Without an ollama binary (Colab) it stops after writing the Modelfile.
set -euo pipefail

BASE=${1:?base HF dir}
ADAPTER=${2:?adapter dir, or - for the base model}
NAME=${3:?Ollama model name}
QUANT=${4:-Q4_K_M}

ROOT=$(cd "$(dirname "$0")/.." && pwd)
LLAMA=${LLAMA:-"$ROOT/training/data/llama.cpp"}
PY=${PY:-"$ROOT/training/.venv/bin/python"}
WORK=${WORK:-"$ROOT/training/runs/export/${NAME//[:\/]/_}"}
mkdir -p "$WORK"

if [[ "$ADAPTER" != "-" ]]; then
  echo "→ merging LoRA into $WORK/merged"
  "$PY" - "$BASE" "$ADAPTER" "$WORK/merged" <<'EOF'
import shutil, sys
from pathlib import Path
import torch
from huggingface_hub import snapshot_download
from peft import PeftModel
from transformers import AutoProcessor, Qwen3VLForConditionalGeneration
base, adapter, out = sys.argv[1:4]
if not Path(base).exists():
    base = snapshot_download(base)
device = "cuda" if torch.cuda.is_available() else "cpu"
model = Qwen3VLForConditionalGeneration.from_pretrained(base, dtype=torch.bfloat16).to(device)
model = PeftModel.from_pretrained(model, adapter).merge_and_unload()
model.save_pretrained(out, safe_serialization=True)
AutoProcessor.from_pretrained(base).save_pretrained(out)
for f in ("chat_template.json", "generation_config.json", "preprocessor_config.json", "video_preprocessor_config.json"):
    if (Path(base) / f).exists():
        shutil.copy(Path(base) / f, Path(out) / f)
print("  ok")
EOF
  SRC="$WORK/merged"
else
  SRC="$BASE"
fi
[[ -d "$SRC" ]] || SRC=$("$PY" -c "from huggingface_hub import snapshot_download as d; print(d('$SRC'))")

export PYTHONPATH="$LLAMA:$LLAMA/gguf-py"
echo "→ text GGUF (bf16 → $QUANT)"
"$PY" "$LLAMA/convert_hf_to_gguf.py" "$SRC" --outtype bf16 --outfile "$WORK/text-bf16.gguf" >/dev/null 2>&1
"$LLAMA/build/bin/llama-quantize" "$WORK/text-bf16.gguf" "$WORK/text-$QUANT.gguf" "$QUANT" >/dev/null 2>&1
rm -f "$WORK/text-bf16.gguf"
echo "→ vision projector GGUF (f16)"
"$PY" "$LLAMA/convert_hf_to_gguf.py" "$SRC" --mmproj --outtype f16 --outfile "$WORK/mmproj-f16.gguf" >/dev/null 2>&1

cat > "$WORK/Modelfile" <<EOF
FROM $WORK/text-$QUANT.gguf
FROM $WORK/mmproj-f16.gguf
TEMPLATE {{ .Prompt }}
RENDERER qwen3-vl-instruct
PARSER qwen3-vl-instruct
PARAMETER temperature 1
PARAMETER top_k 20
PARAMETER top_p 0.95
EOF
rm -rf "$WORK/merged"
ls -lh "$WORK"/*.gguf | awk '{print "  " $5 "  " $NF}'
if command -v ollama >/dev/null; then
  echo "→ ollama create $NAME"
  ollama create "$NAME" -f "$WORK/Modelfile" >/dev/null
  echo "✓ done: VISION_MODEL=$NAME"
else
  echo "✓ GGUF files and Modelfile in $WORK"
fi
