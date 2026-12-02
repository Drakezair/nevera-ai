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
  - qwen3-vl
  - food
  - ingredients
---

# Nevera AI vision · Qwen3-VL-4B LoRA

LoRA adapter for [Qwen/Qwen3-VL-4B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct)
that lists the ingredients visible in a food or fridge photo as JSON, with Spanish
names. It powers the vision step of [Nevera AI](https://neveraai.ownlab.cloud)
(photo → ingredients → recipes), served locally with Ollama.

| | |
|---|---|
| Code | <https://github.com/Drakezair/nevera-ai> |
| Training notebook | [Open in Kaggle](https://kaggle.com/kernels/welcome?src=https://github.com/Drakezair/nevera-ai/blob/main/training/finetune.ipynb) · [Open in Colab](https://colab.research.google.com/github/Drakezair/nevera-ai/blob/main/training/finetune.ipynb) |
| Dataset | [{{dataset}}](https://huggingface.co/datasets/{{dataset}}) |
| GGUF for Ollama | [{{gguf}}](https://huggingface.co/{{gguf}}) |

## Why

The base model is precise but misses about a third of the verified ingredients on
real photos. The goal is higher recall without losing precision or the ability to
name foods outside the labeled vocabulary.

## Process

1. **Data.** CC BY photos from Open Images V7 with human-verified labels for 34 food
   classes. Training photos come from the test split; the benchmark from the
   validation split.
2. **Targets.** Self-distillation with label correction: the base model labels each
   photo with the production prompt and post-processing, then verified-absent items
   are removed, verified items it missed are added and everything unverifiable is
   kept. Details and counts in the dataset card.
3. **Training.** LoRA on the language model only (vision encoder frozen), loss on the
   answer tokens only, best adapter by validation loss.
4. **Export.** Merged into the base model and converted to GGUF (Q4_K_M text + f16
   vision projector) for Ollama.
5. **Evaluation.** The served GGUF is scored on the 85-photo benchmark with the same
   pipeline as the base model.

## Training

```json
{{summary}}
```

![Loss curve](training/loss.png)

## Results

{{results}}

## Usage

With Ollama, download the GGUF repo and create the model from its `Modelfile`:

```bash
hf download {{gguf}} --local-dir nevera-vision-4b
ollama create nevera-vision:4b -f nevera-vision-4b/Modelfile
```

With transformers and PEFT:

```python
from peft import PeftModel
from transformers import AutoProcessor, Qwen3VLForConditionalGeneration

base = Qwen3VLForConditionalGeneration.from_pretrained(
    "Qwen/Qwen3-VL-4B-Instruct", dtype="auto"
)
model = PeftModel.from_pretrained(base, "{{adapter}}")
processor = AutoProcessor.from_pretrained("Qwen/Qwen3-VL-4B-Instruct")
```

The prompts it was trained with are in
[`backend/app/services/prompts.py`](https://github.com/Drakezair/nevera-ai/blob/main/backend/app/services/prompts.py).

## Limitations

- Ingredient names are Spanish.
- Trained and scored on 34 Open Images classes; foods outside them are kept from the
  base model but not measured.
- Small models still confuse similar foods and miss items in the back of a shelf.

## License

Apache 2.0, as the base model. Training images are CC BY 2.0 and annotations CC BY 4.0;
see the dataset card for attribution.
