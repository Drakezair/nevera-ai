---
base_model: Qwen/Qwen3-VL-4B-Instruct
library_name: peft
license: apache-2.0
language:
  - es
pipeline_tag: image-text-to-text
datasets:
  - {{dataset}}
tags:
  - lora
  - peft
  - qwen3-vl
  - vision-language
  - self-distillation
  - food
  - ingredients
---

# Nevera AI vision · Qwen3-VL-4B LoRA

LoRA adapter for [Qwen/Qwen3-VL-4B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct)
that reads a photo of a fridge, pantry or plate and lists the ingredients it sees as
JSON, with Spanish names. It is the vision step of [Nevera AI](https://neveraai.ownlab.cloud):
photo → ingredients → recipe suggestions, served locally with Ollama at zero API cost.

| | |
|---|---|
| Live app | <https://neveraai.ownlab.cloud> (benchmark results at [/evals](https://neveraai.ownlab.cloud/evals)) |
| Code | <https://github.com/Drakezair/nevera-ai> |
| Training notebook | [Open in Kaggle](https://kaggle.com/kernels/welcome?src=https://github.com/Drakezair/nevera-ai/blob/main/training/finetune.ipynb) · [Open in Colab](https://colab.research.google.com/github/Drakezair/nevera-ai/blob/main/training/finetune.ipynb) |
| Dataset | [{{dataset}}](https://huggingface.co/datasets/{{dataset}}) |
| GGUF for Ollama | [{{gguf}}](https://huggingface.co/{{gguf}}) |

## Model details

| | |
|---|---|
| Developed by | [luisandrademe](https://huggingface.co/luisandrademe) |
| Model type | LoRA adapter for a vision-language model (image + text → text) |
| Base model | Qwen/Qwen3-VL-4B-Instruct (4.4 B parameters) |
| Trainable parameters | {{trainable}} (language model only) |
| Output language | Spanish ingredient names, English JSON keys |
| License | Apache 2.0 |

### Output format

The model answers with one JSON object. `quantity` is free text and `confidence` is
`alta`, `media` or `baja`:

```json
{"ingredients": [
  {"name": "tomate", "quantity": "4 unidades", "confidence": "alta"},
  {"name": "leche", "quantity": "1 botella", "confidence": "media"}
]}
```

In the app the call uses Ollama's JSON-schema `format`, `temperature` 0.1 and
`repeat_penalty` 1.1, and names are normalized afterwards (accents, plurals, aliases,
duplicates).

## Why fine-tune

On real photos the base model is precise but conservative: it names few items it
isn't sure about and misses roughly a third of the human-verified ingredients. The
goal is higher recall without losing precision, while keeping the model's ability to
name foods outside any fixed label set, because users photograph whatever is in
their fridge.

## Training data

[{{dataset}}](https://huggingface.co/datasets/{{dataset}}): CC BY photos from
[Open Images V7](https://storage.googleapis.com/openimages/web/index.html) with
human-verified image-level labels for 34 food classes mapped to Spanish names.
Training photos come from the Open Images **test** split and the benchmark from the
**validation** split, so no photo is shared.

Targets are built by **self-distillation with label correction**:

1. The base model labels each photo with the exact production prompt, image size
   (768 px) and post-processing.
2. Its answer is corrected only where Open Images has verified labels: items verified
   absent are removed (hallucinations), verified items it missed are added, verified
   items it found are kept with confidence `alta`.
3. Everything that can't be checked (foods outside the 34 classes) is kept as the base
   model said it.

Training only on the 34-class labels would teach the model to stop naming everything
else. Correcting its own answers keeps its vocabulary and style and fixes only the
mistakes that can be verified.

{{teacher_stats}}

## Training procedure

LoRA on the attention and MLP projections of the language model; the vision encoder
and projector stay frozen. The loss is computed on the answer tokens only. The adapter
with the lowest validation loss is kept.

{{hyperparameters}}

### Loss

![Loss curve](training/loss.png)

{{checkpoints}}

The targets are mostly the model's own answers, so the loss starts low and falls
quickly; what matters is the benchmark below, scored on photos it never saw.

Raw logs: [`training/log.jsonl`](training/log.jsonl) (every optimizer step) and
[`training/summary.json`](training/summary.json).

## Export

The adapter is merged into the base model in bf16 and converted with llama.cpp the
same way as the official Ollama model: Q4_K_M text weights plus an f16 vision
projector (mmproj), and a Modelfile with the `qwen3-vl-instruct` renderer and parser.
Ollama cannot load a Qwen3-VL fine-tune from safetensors on macOS, which is why the
GGUF route is used.

## Evaluation

The served GGUF is scored with the same pipeline as the base model: 85 Open Images
validation photos, production prompt and post-processing. Following the Open Images
challenge protocol, only verified classes count as positives, unverified classes are
not scored either way, and names outside the vocabulary are reported separately as
"out-of-vocabulary per photo" rather than counted as errors.

{{results}}

## Usage

### Ollama (how the app serves it)

```bash
hf download {{gguf}} --local-dir nevera-vision-4b
ollama create nevera-vision:4b -f nevera-vision-4b/Modelfile
ollama run nevera-vision:4b "Lista los ingredientes" ./fridge.jpg
```

### transformers + PEFT

```python
from peft import PeftModel
from transformers import AutoProcessor, Qwen3VLForConditionalGeneration

base = Qwen3VLForConditionalGeneration.from_pretrained(
    "Qwen/Qwen3-VL-4B-Instruct", dtype="auto", device_map="auto"
)
model = PeftModel.from_pretrained(base, "{{adapter}}")
processor = AutoProcessor.from_pretrained("Qwen/Qwen3-VL-4B-Instruct")
```

Use the system and user prompts from
[`backend/app/services/prompts.py`](https://github.com/Drakezair/nevera-ai/blob/main/backend/app/services/prompts.py);
the model was trained with them.

## Intended use and limitations

- Built for kitchen photos: fridges, pantries, groceries, plates. Not a general
  object detector and not for dietary, allergy or food-safety decisions.
- Ingredient names are Spanish.
- Recall is measured on 34 Open Images classes; foods outside them are kept from the
  base model but not scored.
- Quantities are rough estimates.
- A 4 B model still confuses similar foods (orange vs. grapefruit) and misses items
  at the back of a crowded shelf.

## License and attribution

Apache 2.0, as the base model. Training images are CC BY 2.0 by their Flickr authors
and Open Images annotations CC BY 4.0 (Google LLC); attribution for every photo is in
the dataset.
