# Evals

`run_eval.py` imports the backend code (image preprocessing, pipeline,
normalization, validation), so it measures exactly what runs in production.

## Metrics

**Vision**, per image and overall, with one-to-one matching on normalized names
(accents, plurals, aliases such as `jitomate → tomate`, word subsets): precision,
recall, F1 (micro and macro), p50/p95 latency and tokens/s.

**Recipes**, on the cases in `dataset/recipe_cases.json`:
- share of recipes whose `missing` list is consistent with the user's ingredients,
  before and after deterministic validation;
- share that respects max time and diet, before and after.

## Datasets

| Dataset | Source | Used for |
|---|---|---|
| `openimages` | Open Images V7 validation split, real photos | Main benchmark |
| `synthetic` | Pillow illustrations (`make_synthetic.py`) | Pipeline smoke test |
| `photos` | Your own photos (git-ignored) | Optional |

### Open Images

Built by `training/prepare_openimages.py` (`make data`). Only CC BY 2.0 images are
kept; annotations are CC BY 4.0 by Google. Per-image attribution is written to
`dataset/openimages/ATTRIBUTION.csv`. The images are git-ignored and downloaded
on demand.

Scoring follows the Open Images challenge protocol:
- `expected`: vocabulary classes verified present by humans;
- `ignore`: classes never verified for that image, not scored either way;
- predictions outside the 34-class vocabulary are not scored (reported as
  `oov_per_image`);
- pairs annotators label interchangeably (`naranja|pomelo`, `pepino|calabacín`,
  `calabaza|melón`) count as one alternative.

Images whose answer is still invalid JSON after the retry are counted in
`errors` and excluded from the metrics.

## Usage

```bash
make eval                               # default models, Ollama on localhost
make eval MODEL=qwen3-vl:2b-instruct    # another model or quantization
make eval-real                          # Open Images, vision only
make eval-mock                          # no Ollama
backend/.venv/bin/python evals/run_eval.py --help
backend/.venv/bin/python evals/run_eval.py --table
```

Each run writes `results/<model>-<date>.json`. The API serves them at
`GET /api/evals` and the site shows them on `/evals`, grouped by dataset.

## Your own photos

1. Copy photos into `dataset/photos/`.
2. List what is actually visible in `dataset/photos/labels.json`:
   ```json
   { "fridge-monday.jpg": ["huevo", "leche", "tomate", "queso"] }
   ```
   Singular, lowercase, Spanish names. Remove the `_instrucciones` key and the example.
3. Run `make eval`; it picks up `dataset/photos` once it lists a photo, or pass
   `--dataset evals/dataset/photos`.
