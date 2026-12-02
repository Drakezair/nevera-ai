# Arquitectura

```mermaid
flowchart LR
    subgraph Vercel
        FE["Next.js 16<br/>(estático, App Router)"]
    end
    subgraph VPS["VPS Hostinger · Dokploy"]
        TR["Traefik<br/>HTTPS + dominio"] --> API["FastAPI<br/>1 worker uvicorn"]
        API <--> RD[("Redis<br/>rate limit")]
    end
    subgraph Mac["Mac Apple Silicon"]
        OL["Ollama :11434<br/>qwen3-vl:4b-instruct<br/>qwen2.5:3b"]
    end
    U(("Navegador")) -->|carga la app| FE
    U -->|"fetch HTTPS + CORS<br/>(sin proxy serverless)"| TR
    API -->|"Tailscale (WireGuard)<br/>OLLAMA_URL=http://100.x:11434"| OL
```

## Flujo de una petición `/api/analyze`

```mermaid
sequenceDiagram
    participant B as Navegador
    participant A as FastAPI (VPS)
    participant R as Redis
    participant O as Ollama (Mac)
    B->>B: reduce la foto a 1280 px (canvas)
    B->>A: POST /api/analyze (multipart)
    A->>R: ZADD/ZCARD ventana deslizante por IP
    alt supera RATE_LIMIT_PER_HOUR
        A-->>B: 429 + Retry-After
    end
    A->>A: valida tipo/tamaño · EXIF · 768 px · JPEG
    A->>A: cola (Semaphore MAX_CONCURRENT, 429 si > MAX_QUEUE)
    A->>O: POST /api/chat {format: JSON Schema, stream:false, keep_alive}
    alt Mac apagado / timeout / modelo ausente
        A-->>B: 503 {demo_available: true}
    end
    O-->>A: JSON estructurado + métricas (eval_count, eval_duration)
    A->>A: normaliza (acentos, plural, alias), deduplica, filtra basura
    A-->>B: {ingredients, model, latency_ms, timings_ms}
```

## Piezas del backend

| Módulo | Responsabilidad |
|---|---|
| `app/config.py` | `Settings` (pydantic-settings), todo por env |
| `app/llm/ollama.py` | Cliente `/api/chat` nativo, salida estructurada, mapeo de errores → `LLMUnavailable` / `LLMBadOutput` |
| `app/llm/mock.py` | Respuestas realistas sin Ollama; imita errores típicos para ejercitar la validación |
| `app/services/images.py` | Validación, EXIF, redimensionado, recompresión |
| `app/services/normalize.py` | Normalización determinista de nombres en español |
| `app/services/validation.py` | Recalcula `missing`/`uses`, filtra tiempo/dieta, lista de compras |
| `app/services/pipeline.py` | Orquestación con reintento; reutilizada por `evals/run_eval.py` |
| `app/queue.py` | Cola en memoria (por eso 1 worker) |
| `app/ratelimit.py` | Ventana deslizante en Redis con fallback en memoria |
| `app/logging_setup.py` | Logs JSON con `request_id` y tiempos por etapa |

## Por qué un solo worker

La cola (`asyncio.Semaphore`) y el contador de espera viven en la memoria del
proceso. Con N workers habría N colas independientes y el Mac recibiría hasta N×
`MAX_CONCURRENT` inferencias simultáneas, justo lo que queremos evitar. La API
apenas usa CPU (espera I/O del Mac), así que un worker asíncrono basta. Si algún
día hiciera falta escalar, la cola debería moverse a Redis.
