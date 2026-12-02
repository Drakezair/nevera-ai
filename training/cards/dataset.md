# Nevera AI ingredients

Real food photos labeled with the ingredients a cook would see, built to evaluate
and fine-tune the vision model behind [Nevera AI](https://neveraai.ownlab.cloud)
(photo of your fridge → ingredients → recipes). Ingredient names are Spanish.

Code: <https://github.com/Drakezair/nevera-ai>

## Configs

| Config | Split | Rows | Use |
|---|---|---:|---|
| `sft` | `train` | {{train}} | LoRA fine-tuning |
| `sft` | `validation` | {{validation}} | Early stopping |
| `eval` | `test` | {{test}} | Benchmark, never used for training |

`sft` comes from the Open Images V7 **test** split and `eval` from the
**validation** split, so no image is shared between training and evaluation.

```python
from datasets import load_dataset

train = load_dataset("luisandrademe/nevera-ingredients", "sft", split="train")
test = load_dataset("luisandrademe/nevera-ingredients", "eval", split="test")
```

## Fields

**`sft`**

- `image`: photo resized to 768 px on the long side (the production input size).
- `target`: the training answer, compact JSON `{"ingredients": [{"name", "quantity", "confidence"}]}`.
- `teacher`: the base model's raw answer before correction.
- `expected`: vocabulary classes verified present by Open Images annotators.

**`eval`**

- `image`: photo resized to 1024 px on the long side.
- `expected`: vocabulary classes verified present; alternatives annotators confuse are
  joined with `|` (for example `naranja|pomelo`).
- `ignore`: vocabulary classes never verified for that image; not scored.

Both configs carry attribution columns: `title`, `author`, `author_url`, `source_url`, `license`.

## How the training targets were built

Self-distillation with label correction. The base model ({{teacher}}) labeled each
photo through the production pipeline (same prompt, same JSON schema, same image
size), and its answer was corrected only where Open Images has human-verified labels:

| Teacher item | Open Images | Action |
|---|---|---|
| verified present | present | keep, confidence `alta` |
| outside the vocabulary | — | keep as is |
| class not verified for the image | — | keep as is |
| verified absent | absent | remove (hallucination) |
| missing from the answer | present | add (omission) |

Training only on the 34-class labels would teach the model to stop naming everything
else; correcting its own answers keeps its vocabulary and style while fixing
verifiable mistakes.

Correction counts:

```json
{{stats}}
```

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
