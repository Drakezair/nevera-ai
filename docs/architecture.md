# Architecture

```mermaid
flowchart LR
    subgraph Vercel
        FE["Next.js 16<br/>(static, App Router)"]
    end
    subgraph VPS["Hostinger VPS · Dokploy"]
        TR["Traefik<br/>HTTPS + domain"] --> API["FastAPI<br/>1 uvicorn worker"]
        API <--> RD[("Redis<br/>rate limit")]
    end
    subgraph Mac["Apple Silicon Mac"]
        OL["Ollama :11434<br/>qwen3-vl:4b-instruct<br/>qwen2.5:3b"]
    end
    U(("Browser")) -->|loads the app| FE
    U -->|"fetch over HTTPS + CORS<br/>(no serverless proxy)"| TR
    API -->|"Tailscale (WireGuard)<br/>OLLAMA_URL=http://100.x:11434"| OL
```

## `/api/analyze` request flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as FastAPI (VPS)
    participant R as Redis
    participant O as Ollama (Mac)
    B->>B: downscale to 1280 px (canvas)
    B->>A: POST /api/analyze (multipart)
    A->>R: ZADD/ZCARD sliding window per IP
    alt over RATE_LIMIT_PER_HOUR
        A-->>B: 429 + Retry-After
    end
    A->>A: validate type/size · EXIF · 768 px · JPEG
    A->>A: queue (Semaphore MAX_CONCURRENT, 429 above MAX_QUEUE)
    A->>O: POST /api/chat {format: JSON Schema, stream:false, keep_alive}
    alt Mac off / timeout / model missing
        A-->>B: 503 {demo_available: true}
    end
    O-->>A: structured JSON + metrics (eval_count, eval_duration)
    A->>A: normalize (accents, plurals, aliases), dedupe, drop junk
    A-->>B: {ingredients, model, latency_ms, timings_ms}
```

## Backend modules

| Module | Responsibility |
|---|---|
| `app/config.py` | `Settings` (pydantic-settings), everything from env |
| `app/llm/ollama.py` | Native `/api/chat` client, structured output, error mapping to `LLMUnavailable` / `LLMBadOutput` |
| `app/llm/mock.py` | Realistic responses without Ollama; mimics typical small-model mistakes to exercise validation |
| `app/services/images.py` | Validation, EXIF, resize, recompression |
| `app/services/normalize.py` | Deterministic normalization of Spanish ingredient names |
| `app/services/validation.py` | Recomputes `missing`/`uses`, filters by time and diet, builds the shopping list |
| `app/services/pipeline.py` | Orchestration with retry; reused by `evals/run_eval.py` |
| `app/queue.py` | In-memory queue (hence one worker) |
| `app/ratelimit.py` | Redis sliding window with in-memory fallback |
| `app/logging_setup.py` | JSON logs with `request_id` and per-stage timings |

## Why a single worker

The queue (`asyncio.Semaphore`) and the waiting counter live in process memory.
N workers would mean N independent queues and up to N × `MAX_CONCURRENT`
concurrent inferences on the Mac, which is exactly what the queue prevents. The
API is I/O bound, so one async worker is enough. Scaling out would require moving
the queue to Redis.
