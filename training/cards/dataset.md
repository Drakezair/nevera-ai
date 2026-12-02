# Nevera AI ingredients

Real food photos labeled with the ingredients a cook would see, built to evaluate
and fine-tune the vision model behind [Nevera AI](https://neveraai.ownlab.cloud)
(photo of your fridge → ingredients → recipes). Ingredient names are Spanish.

Code: <https://github.com/Drakezair/nevera-ai> ·
Notebook: [Open in Kaggle](https://kaggle.com/kernels/welcome?src=https://github.com/Drakezair/nevera-ai/blob/main/training/finetune.ipynb) · [Open in Colab](https://colab.research.google.com/github/Drakezair/nevera-ai/blob/main/training/finetune.ipynb) ·
Adapter: [luisandrademe/nevera-vision-4b-lora](https://huggingface.co/luisandrademe/nevera-vision-4b-lora) ·
GGUF: [luisandrademe/nevera-vision-4b-GGUF](https://huggingface.co/luisandrademe/nevera-vision-4b-GGUF) ·
Benchmark results: [neveraai.ownlab.cloud/evals](https://neveraai.ownlab.cloud/evals)

## Configs

| Config | Split | Rows | Use |
|---|---|---:|---|
| `pool` | `train` | {{pool}} | Raw photos with verified labels, source of `sft` |
| `sft` | `train` | {{train}} | LoRA fine-tuning |
| `sft` | `validation` | {{validation}} | Early stopping |
| `eval` | `test` | {{test}} | Benchmark, never used for training |

`pool` and `sft` come from the Open Images V7 **test** split and `eval` from the
**validation** split, so no image is shared between training and evaluation.

```python
from datasets import load_dataset

train = load_dataset("luisandrademe/nevera-ingredients", "sft", split="train")
test = load_dataset("luisandrademe/nevera-ingredients", "eval", split="test")
```

## Fields

**`pool`** and **`eval`**

- `image`: photo resized to 1024 px on the long side.
- `expected`: vocabulary classes verified present; alternatives annotators confuse are
  joined with `|` (for example `naranja|pomelo`).
- `ignore`: vocabulary classes never verified for that image; not scored.

**`sft`**

- `image`: the 768 px JPEG the model sees in production.
- `target`: the training answer, compact JSON `{"ingredients": [{"name", "quantity", "confidence"}]}`.
- `teacher`: the base model's answer before correction.
- `expected`: vocabulary classes verified present.

Every config carries attribution columns: `title`, `author`, `author_url`, `source_url`, `license`.

## How the training targets were built

Self-distillation with label correction, run in the fine-tuning notebook. The base model
({{teacher}}) labeled each selected `pool` photo with the production prompt, image
size and post-processing (name normalization, deduplication), using greedy decoding
with `repetition_penalty` 1.1 as in production. Its answer was then corrected only
where Open Images has human-verified labels:

| Teacher item | Open Images | Action |
|---|---|---|
| verified present | present | keep, confidence `alta` |
| outside the vocabulary | — | keep as is |
| class not verified for the image | — | keep as is |
| verified absent | absent | remove (hallucination) |
| missing from the answer | present | add (omission) |

Training only on the 34-class labels would teach the model to stop naming everything
else; correcting its own answers keeps its vocabulary and style while fixing
verifiable mistakes. The raw teacher answers are in `teacher/`.

{{stats}}

Raw counts: [`sft_stats.json`](sft_stats.json).

## Vocabulary

{{vocabulary_size}} Open Images classes mapped to Spanish names: {{vocabulary}}.

## Scoring protocol (`eval`)

Following the Open Images challenge: only `expected` classes count as positives,
`ignore` classes are not scored either way, and predictions outside the vocabulary
are not scored. Names are normalized (accents, plurals, aliases) before matching.

## License and attribution

- Images: CC BY 2.0, each by its Flickr author (see the attribution columns). They
  were resized and recompressed; no other changes.
- Open Images annotations: CC BY 4.0, Google LLC.
- `target` and `teacher` fields: derived from outputs of Qwen3-VL (Apache 2.0).

Open Images: Kuznetsova et al., "The Open Images Dataset V4", IJCV 2020.
<https://storage.googleapis.com/openimages/web/index.html>
