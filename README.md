# Nevera AI

**Photo of your fridge → ingredients → three recipes with what you already have.**
A vision model and a text model run on a Mac with Ollama and are served to the
internet by a FastAPI backend on a VPS. Zero AI API cost.

Live: <https://neveraai.ownlab.cloud> (Spanish and English UI)

![Landing](docs/screenshots/landing-desktop.png)

| Recipes (dark) | Ingredients (mobile) |
|---|---|
| ![Recipes](docs/screenshots/recipes-desktop-dark.png) | ![Ingredients](docs/screenshots/ingredients-mobile.png) |

![Evals](docs/screenshots/evals-desktop.png)

## What it does

1. Upload or take a photo (drag and drop, `capture="environment"` on mobile).
2. A local vision model lists only the visible ingredients, with a confidence level.
3. Fix the list with editable chips; 3–4B models make mistakes.
4. Pick diet, time and servings, and get three recipes with the missing items
   highlighted and a consolidated shopping list.

It runs locally for three reasons: kitchen photos never leave the house, the
marginal cost is zero, and it shows that a small LLM can go to production when the
engineering around it does the heavy lifting: structured output, deterministic
validation, queueing, evals and fine-tuning.

## Architecture

```mermaid
flowchart LR
    U(("Browser")) -->|static app| FE["Next.js<br/>Vercel"]
    U -->|"HTTPS + CORS"| TR["Traefik<br/>Dokploy"]
    subgraph VPS
        TR --> API["FastAPI<br/>queue · rate limit · validation"]
        API <--> R[("Redis")]
    end
    API -->|"Tailscale<br/>100.x:11434"| OL["Ollama on the Mac<br/>qwen3-vl:4b · qwen2.5:3b"]
```

The browser never talks to the Mac. Details in [`docs/architecture.md`](docs/architecture.md).

## Design decisions

- **Structured output.** Pydantic models (`VisionLLM`, `RecipesLLM`) are turned into
  JSON Schema and sent in the `format` field of `POST /api/chat` (`stream:false`,
  `keep_alive`, `temperature 0.1`). No free-text parsing. Invalid JSON is retried
  once.
- **Repetition loops.** On busy photos the 2B model would emit the same item dozens
  of times until `num_predict` cut the JSON, failing 24 of 85 Open Images photos.
  A `repeat_penalty` on the vision call fixes it; a sweep picked the smallest value
  with zero failures:

  | `repeat_penalty` | Failed photos (2B) | F1 Open Images | F1 synthetic |
  |---|---:|---:|---:|
  | none | 24 / 85 | — | 0.698 |
  | 1.05 | 5 / 85 | 0.745 | 0.679 |
  | **1.10** | **0 / 85** | **0.730** | **0.691** |
  | 1.15 | 0 / 85 | 0.723 | 0.481 |

  A JSON Schema `maxItems` cap was tested too: it produced valid JSON but kept the
  repeated items. The penalty is not applied to recipes, which legitimately repeat
  ingredient names.
- **Deterministic validation** (`backend/app/services/validation.py`). The LLM
  proposes, rules decide: drop from `missing` what the user already has, add what
  the model forgot, recompute `uses` and "you have X of Y", discard recipes over
  `max_minutes` or obviously breaking the diet (word lists with exceptions such as
  "leche de coco"), and consolidate the shopping list. In the evals, the model's
  `missing` list was consistent in **17 %** of recipes and in **100 %** after
  validation.
- **Normalization** (`normalize.py`): lowercase, plural to singular, regional
  aliases (`jitomate → tomate`, `palta → aguacate`), junk removal (`estante`,
  `botella`) and accent-insensitive word-subset matching (`pollo` ≈
  `pechuga de pollo`, but `sal` ≠ `salsa`).
- **Queue and rate limit.** The Mac serves one inference at a time:
  `asyncio.Semaphore(MAX_CONCURRENT)` plus a waiting counter. Above `MAX_QUEUE`
  waiting requests the API returns `429` with `queue_position`. Rate limiting is a
  per-IP sliding window in Redis (sorted set). The client IP is read from
  `X-Forwarded-For` at position `-TRUSTED_PROXY_HOPS`, because Traefik appends the
  real IP and anything to the left can be spoofed. If Redis is down, limiting falls
  back to memory.
- **Single uvicorn worker.** The queue lives in process memory; N workers would
  mean N queues and N× load on the Mac. The API is I/O bound, so one async worker
  is enough.
- **Demo mode.** If Ollama is unreachable (Mac asleep, timeout, missing model) the
  API returns `503 {"demo_available": true}`, the header shows "Model offline" and
  the UI offers `GET /api/demo`. If the API is down too, the frontend uses an
  embedded copy. The app never looks broken.
- **The frontend calls the API directly.** No Vercel serverless proxy, so a
  30–60 s inference never hits an intermediate timeout. CORS is restricted to the
  frontend origin.
- **`LLM_MODE=mock`.** Realistic responses that mimic typical small-model mistakes
  (plurals, duplicates, inconsistent `missing`, ignored time limits) for UI work,
  tests and CI without Ollama.
- **Images.** The browser downscales to 1280 px before upload. The backend checks
  the real type with Pillow, fixes EXIF orientation, resizes to 768 px and
  recompresses to JPEG. Fewer image tokens, faster inference.
- **Observability.** JSON logs with `request_id` and per-stage timings (`resize`,
  `queue_wait`, `inference`). Ollama metrics (`eval_count / eval_duration` →
  tokens/s) are surfaced in the UI ("Under the hood").

### Models

| Role | Default | Why |
|---|---|---|
| Vision | `nevera-vision:4b` (3.3 GB) in production; `qwen3-vl:4b-instruct` by default | The fine-tune of `qwen3-vl:4b-instruct` described below (`make pull-model`). `qwen2.5vl:3b` exists but does not load on **Ollama 0.40.x** (`unknown model architecture: 'qwen25vl'`). |
| Vision (low RAM) | `qwen3-vl:2b-instruct` (1.9 GB) | 2× faster, lower F1, more repetition loops (see evals). |
| Text | `qwen2.5:3b` (1.9 GB) | Follows the schema reliably. |

The `-instruct` variants are used because `-thinking` ones emit long reasoning
before the JSON. Both are configurable with `VISION_MODEL` and `TEXT_MODEL`.

## Evals

Measured on a 16 GB M4 Mac with Ollama 0.40.19. The main benchmark uses real
photos from **Open Images V7** (CC BY 2.0 images, CC BY 4.0 annotations), scored
only on human-verified labels; see [`evals/README.md`](evals/README.md) for the
protocol.

| Vision model | Dataset | Photos | Precision | Recall | F1 | p50 | p95 | tok/s |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `nevera-vision:4b` (fine-tuned) | Open Images (real) | 85 | **0.969** | **0.723** | **0.828** | 6.7 s | 8.1 s | 32.7 |
| `qwen3-vl:4b-instruct` | Open Images (real) | 85 | 0.958 | 0.653 | 0.777 | 8.7 s | 12.2 s | 33.0 |
| `qwen3-vl:2b-instruct` | Open Images (real) | 85 | 0.945 | 0.595 | 0.730 | 5.3 s | 8.5 s | 60.9 |
| `nevera-vision:4b` (fine-tuned) | synthetic | 6 | 0.815 | 0.759 | 0.786 | 8.3 s | 9.5 s | 27.2 |
| `qwen3-vl:4b-instruct` | synthetic | 6 | 0.852 | 0.793 | 0.821 | 9.8 s | 11.1 s | 33.0 |
| `qwen3-vl:2b-instruct` | synthetic | 6 | 0.731 | 0.655 | 0.691 | 6.0 s | 6.7 s | 60.7 |

The base models are precise but miss about a third of the verified items; the
fine-tuned model recovers part of that (recall 0.653 → 0.723) without losing
precision. Out-of-vocabulary predictions (0.8–1.8 per photo) are not scored.

| Text model | Recipes | `missing` consistent (before → after) | Respects time/diet (before → after) |
|---|---:|---|---|
| `qwen2.5:3b` | 18 | 16.7 % → **100 %** | 100 % → **100 %** |

## Fine-tuning

LoRA fine-tuning of the vision model, aimed at recall: the base model is precise
but misses about a third of the verified ingredients.
Photo-by-photo before/after: [neveraai.ownlab.cloud/es/fine-tuning](https://neveraai.ownlab.cloud/es/fine-tuning).

[![Open in Kaggle](https://kaggle.com/static/images/open-in-kaggle.svg)](https://kaggle.com/kernels/welcome?src=https://github.com/Drakezair/nevera-ai/blob/main/training/finetune.ipynb)
[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Drakezair/nevera-ai/blob/main/training/finetune.ipynb)
· Dataset: [luisandrademe/nevera-ingredients](https://huggingface.co/datasets/luisandrademe/nevera-ingredients)
· Adapter: [luisandrademe/nevera-vision-4b-lora](https://huggingface.co/luisandrademe/nevera-vision-4b-lora)
· GGUF: [luisandrademe/nevera-vision-4b-GGUF](https://huggingface.co/luisandrademe/nevera-vision-4b-GGUF)

| Step | Where | How |
|---|---|---|
| 1. Download a CC BY subset of Open Images: eval set (validation split) and training pool (test split), publish both | Any machine | `make data hf-dataset` |
| 2. Teacher pass: the base model labels 700 pool photos; answers are corrected with verified labels (below) | Kaggle or Colab GPU | [`training/finetune.ipynb`](training/finetune.ipynb) |
| 3. LoRA training (r=16, language model only, loss on the answer tokens) | Kaggle or Colab GPU | same notebook |
| 4. Merge, convert to GGUF (Q4_K_M text + f16 vision projector), publish | Kaggle or Colab | same notebook |
| 5. Pull the GGUF into Ollama and score it on the same 85 photos | Mac | `make pull-model eval-ft hf-cards` |

**Result.** 578 training photos, 62 min on one free Kaggle T4, validation loss
0.744 → 0.104. On the 85 held-out real photos, served as Q4_K_M through Ollama:

| | Precision | Recall | F1 | Failed | Out-of-vocabulary / photo | p50 |
|---|---:|---:|---:|---:|---:|---:|
| `qwen3-vl:4b-instruct` | 0.958 | 0.653 | 0.777 | 0 | 1.09 | 8.7 s |
| `nevera-vision:4b` | **0.969** | **0.723** | **0.828** | 0 | 0.82 | **6.7 s** |

Recall rises 7 points and precision holds; answers are also shorter, so it is
faster. It names slightly fewer foods outside the 34 scored classes, and on the
6 synthetic fridge photos it is a little behind the base model (F1 0.786 vs.
0.821, a difference of one or two items), so a larger, more varied training set is
the obvious next step.

Each notebook stage saves to the Hub (teacher answers every 50 photos, then the `sft`
config, the adapter, the GGUF), so a dropped session resumes where it stopped. The
Mac that serves the app only spends GPU time on the final eval.

**Training targets.** The base model labels each training photo through the
production pipeline, and its answer is corrected only where Open Images has
human-verified labels: verified-absent items are removed, verified items it missed
are added, and everything it cannot be checked on (classes outside the 34-class
vocabulary or never verified for that photo) is kept. Training on the 34-class
labels alone would teach the model to stop naming everything else.

**Teacher vs. production.** The teacher runs the full-precision model with
transformers, while the app serves a 4-bit GGUF through Ollama, with the same prompt,
image size, post-processing and repetition penalty. Ollama on macOS cannot load a
Qwen3-VL fine-tune from safetensors, so step 4 rebuilds the same two-file GGUF
layout as the official model, and the eval in step 5 measures the model exactly as
it is served.

## Local quickstart

Requirements: Docker and, for real inference, Ollama.

```bash
cp .env.example .env     # optional, defaults work locally
make dev-mock            # everything in Docker, no Ollama → http://localhost:3000
make models && make dev  # with the host Ollama (host.docker.internal)
```

| Command | What it does |
|---|---|
| `make doctor` | Checks Ollama, models, Docker, ports and Tailscale |
| `make test` | Backend ruff, mypy and pytest; frontend lint and typecheck |
| `make e2e` | Playwright (needs `make dev-mock`) |
| `make eval` / `make eval-real` | Evals on the synthetic set / on Open Images |
| `make snapshot` | Refresh the `/evals` fallback copy |
| `make screenshots` | Regenerate `docs/screenshots/` |
| `make help` | Every target |

Local API: <http://localhost:8000/docs> · `GET /api/health` · `POST /api/analyze` ·
`POST /api/recipes` · `GET /api/demo` · `GET /api/evals` · `GET /api/queue`.

## Languages

The frontend is in Spanish and English with per-locale routes (`/es/...`, `/en/...`).

- `src/proxy.ts` redirects unprefixed routes using the `NEXT_LOCALE` cookie (set by
  the header switcher), then `Accept-Language`, then Spanish.
- Typed dictionaries in `src/i18n/dictionaries/{es,en}.ts`; `en` must match the
  shape of `es` or TypeScript fails.
- Every page is prerendered for both locales with `<html lang>`, metadata,
  `hreflang`, OG image and sitemap entries.
- API errors are localized on the client by HTTP status.
- **Limitation:** prompts, normalization and diet rules are Spanish, so detected
  ingredients and generated recipes are Spanish on `/en` too. The UI says so.

## Deployment

- **Frontend → Vercel**, root directory `frontend`.
- **API + Redis → Dokploy** (`docker-compose.yml`) from GitHub, domain on service
  `api`, port 8000.
- **Mac ↔ VPS → Tailscale**: the VPS joins the tailnet and the Mac exposes Ollama
  to tailnet peers only with `tailscale serve`.

Step by step: [`docs/deployment.md`](docs/deployment.md) and [`docs/mac-setup.md`](docs/mac-setup.md).

## Layout

```
backend/    FastAPI · app/{llm,services} · tests/ (no Ollama needed) · multi-stage Dockerfile
frontend/   Next.js 16 App Router · Tailwind 4 · Radix · Framer Motion · e2e/ (Playwright)
evals/      datasets · run_eval.py · results/
training/   Open Images prep · SFT builder · LoRA training · GGUF export
docs/       architecture, Mac setup, deployment, screenshots
scripts/    doctor.sh · setup-mac.sh
docker-compose.yml       production (api + redis)
docker-compose.dev.yml   local (api + redis + frontend with hot reload)
```

## Limitations

- **The Mac must be on** and connected to Tailscale. If it sleeps, the site falls
  back to demo mode.
- **Minimal capacity.** One inference at a time, 10–30 s each; beyond three
  waiting users the API returns 429. It is a portfolio project, not a SaaS.
- **Small models make mistakes**: they confuse similar foods, miss items in the
  back and sometimes invent. That is why the list is editable, low-confidence items
  are flagged and recipe validation does not depend on the LLM.
- **Diet validation catches the obvious** (chicken in a vegetarian recipe, pasta
  in a gluten-free one) with word lists. It is no substitute for reading labels
  when allergies are involved.
- **The queue is in memory**: restarting the API clears it, and it does not scale
  horizontally without moving it to Redis.

## Quality

- Backend: pytest suite (normalization, validation, invalid and oversized files,
  rate limit, full queue → 429, LLM down → 503 with `demo_available`, Ollama client
  with `MockTransport`), ruff and mypy `strict`.
- Frontend: ESLint, TypeScript, static build and Playwright e2e on desktop and
  mobile (full flow in mock mode, demo, 404, i18n redirects and switcher).
- CI: `.github/workflows/ci.yml`.
- Accessibility: visible focus, keyboard navigation, `aria-*`,
  `prefers-reduced-motion`, AA contrast in both themes.

## Data and licenses

Open Images V7 images are CC BY 2.0 (per-image attribution in
`evals/dataset/openimages/ATTRIBUTION.csv`, generated by `make data`); annotations
are CC BY 4.0 by Google. The images are not stored in this repository.
