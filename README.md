# Nevera AI

**Foto de tu nevera → ingredientes → 3 recetas con lo que tienes.** Un modelo de
visión y uno de texto corren en un Mac con Ollama, servidos a internet por una API
FastAPI en un VPS. Cero costo de APIs de IA.

![Landing](docs/screenshots/landing-desktop.png)

| Recetas (oscuro) | Ingredientes (móvil) |
|---|---|
| ![Recetas](docs/screenshots/recipes-desktop-dark.png) | ![Ingredientes](docs/screenshots/ingredients-mobile.png) |

![Evals](docs/screenshots/evals-desktop.png)

## Qué es y por qué corre en local

1. Subes o tomas una foto (drag & drop, `capture="environment"` en móvil).
2. Un modelo de visión **local** lista solo los ingredientes visibles, con confianza.
3. Corriges la lista con chips editables (los modelos de 3–4B se equivocan).
4. Eliges dieta, tiempo y porciones, y recibes 3 recetas con lo que falta resaltado
   y la lista de compras consolidada.

Corre en local por tres razones: las fotos de tu cocina no salen de casa, el costo
marginal es cero y demuestra que se puede llevar un LLM pequeño a producción con
ingeniería alrededor: salida estructurada, validación determinista, colas y evals.

## Arquitectura

```mermaid
flowchart LR
    U(("Navegador")) -->|app estática| FE["Next.js<br/>Vercel"]
    U -->|"HTTPS + CORS"| TR["Traefik<br/>Dokploy"]
    subgraph VPS
        TR --> API["FastAPI<br/>cola · rate limit · validación"]
        API <--> R[("Redis")]
    end
    API -->|"Tailscale<br/>100.x:11434"| OL["Ollama en el Mac<br/>qwen3-vl:4b · qwen2.5:3b"]
```

El navegador **nunca** habla con el Mac. Más detalle en [`docs/architecture.md`](docs/architecture.md).

## Decisiones de diseño

- **Salida estructurada.** Los modelos Pydantic (`VisionLLM`, `RecipesLLM`) se
  convierten a JSON Schema y van en el campo `format` de `POST /api/chat`
  (`stream:false`, `keep_alive`, `temperature 0.1`). No se parsea texto libre. Si el
  JSON aun así es inválido, se reintenta una vez.
- **Validación determinista** (`backend/app/services/validation.py`). El LLM
  propone y las reglas deciden: quitan de `missing` lo que el usuario ya tiene,
  añaden lo que olvidó declarar, recalculan `uses` y "tienes X de Y", descartan
  recetas que superan `max_minutes` o rompen la dieta de forma evidente (listas de
  palabras con excepciones como "leche de coco") y consolidan la lista de compras.
  En los evals reales, el `missing` del modelo era consistente en **0 %** de las
  recetas y tras validar lo es en **100 %**.
- **Normalización** (`normalize.py`): minúsculas, plural → singular, alias
  regionales (`jitomate → tomate`, `palta → aguacate`), basura fuera (`estante`,
  `botella`) y comparación sin acentos por subconjunto de palabras (`pollo` ≈
  `pechuga de pollo`, pero `sal` ≠ `salsa`).
- **Cola y rate limit.** El Mac atiende una inferencia a la vez:
  `asyncio.Semaphore(MAX_CONCURRENT)` con contador de espera. Si hay más de
  `MAX_QUEUE` esperando, la API responde `429` con `queue_position`. El rate limit
  usa una ventana deslizante por IP en Redis (sorted set). La IP se lee de
  `X-Forwarded-For` en la posición `-TRUSTED_PROXY_HOPS`, porque Traefik añade la
  IP real al final y las entradas de la izquierda se pueden falsificar. Si Redis
  cae, el límite pasa a memoria (fail-open controlado).
- **Un solo worker de uvicorn.** La cola vive en memoria del proceso. Con N workers
  habría N colas y el Mac recibiría N× peticiones. La API solo espera I/O, así que
  un worker async basta.
- **Modo demo.** Si Ollama no responde (Mac dormido, timeout, modelo ausente) la API
  devuelve `503 {"demo_available": true}`, el header muestra "Modelo desconectado"
  y la UI ofrece `GET /api/demo`. Si la API tampoco responde, el front usa una copia
  embebida. La app nunca se ve rota.
- **El front llama directo a la API.** No hay funciones serverless de Vercel como
  proxy: una inferencia de 30–60 s no choca con timeouts intermedios. El CORS se
  restringe al dominio del front.
- **`LLM_MODE=mock`.** Respuestas realistas que imitan los errores típicos de un
  modelo pequeño (plurales, duplicados, `missing` inconsistente, ignorar el tiempo),
  para desarrollar la UI, correr los tests y la CI sin Ollama.
- **Imágenes.** El navegador reduce la foto a 1280 px antes de subirla. El backend
  valida el tipo real con Pillow, corrige la orientación EXIF, redimensiona a 768 px
  y recomprime a JPEG. Menos tokens de imagen significa inferencia más rápida.
- **Observabilidad.** Logs JSON con `request_id` y tiempos por etapa (`resize`,
  `queue_wait`, `inference`). Las métricas de Ollama (`eval_count / eval_duration`
  → tokens/s) llegan hasta la UI ("Bajo el capó").

### Modelos: decisión documentada

| Rol | Default | Por qué |
|---|---|---|
| Visión | `qwen3-vl:4b-instruct` (3.3 GB) | El tag pedido `qwen2.5vl:3b` existe, pero en **Ollama 0.40.x** no carga (`unknown model architecture: 'qwen25vl'` con el motor `llama-server`). `qwen3-vl:4b-instruct` es su sucesor directo, con el mismo orden de RAM. |
| Visión (poca RAM) | `qwen3-vl:2b-instruct` (1.9 GB) | 2× más rápido, F1 más bajo y algún bucle de repetición (ver evals). |
| Texto | `qwen2.5:3b` (1.9 GB) | Verificado: funciona y sigue el esquema. |

Se usan las variantes `-instruct` porque las `-thinking` generan razonamiento largo
antes del JSON. Todo se configura con `VISION_MODEL` y `TEXT_MODEL`.

## Resultados de evals

Medidos en un Mac M4 de 16 GB con Ollama 0.40.19 (`make eval`):

| Modelo visión | Dataset | Fotos | Precisión | Recall | F1 | p50 | p95 | tok/s |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `qwen3-vl:4b-instruct` | sintético | 6 | 0.889 | 0.828 | **0.857** | 13.4 s | 16.2 s | 20.6 |
| `qwen3-vl:2b-instruct` | sintético | 5¹ | 0.714 | 0.682 | 0.698 | 6.4 s | 7.9 s | 45.2 |
| `qwen3-vl:4b-instruct` | **tus fotos** | _pendiente_ | _—_ | _—_ | _—_ | _—_ | _—_ | _—_ |

| Modelo texto | Recetas | `missing` consistente (antes → después) | Respeta tiempo/dieta (antes → después) |
|---|---:|---|---|
| `qwen2.5:3b` | 18 | 0 % → **100 %** | 100 % → **100 %** |

¹ Una de las 6 fotos produjo JSON truncado: el modelo de 2B entró en un bucle de
repetición hasta `num_predict`.

> ⚠️ El dataset sintético son ilustraciones dibujadas con Pillow, sin copyright,
> para probar el pipeline. Es más fácil que una foto real. Para tener números
> honestos, pon tus fotos en `evals/dataset/photos/` y ejecuta `make eval`
> (instrucciones en [`evals/README.md`](evals/README.md)).

## Quickstart local

Requisitos: Docker y, para el modo real, Ollama.

```bash
cp .env.example .env     # opcional: los defaults ya funcionan en local
make dev-mock            # todo en Docker, sin Ollama → http://localhost:3000
make models && make dev  # con tu Ollama del Mac (host.docker.internal)
```

Otros comandos:

| Comando | Qué hace |
|---|---|
| `make doctor` | Diagnóstico ✓/✗ de Ollama, modelos, Docker, puertos y Tailscale |
| `make test` | Ruff, mypy y pytest del backend, más lint y typecheck del front |
| `make e2e` | Playwright (requiere `make dev-mock` corriendo) |
| `make eval` / `make eval MODEL=…` | Evals con Ollama local |
| `make logs` / `make down` | Logs y apagado del entorno local |
| `make screenshots` | Regenera `docs/screenshots/` |

API local: <http://localhost:8000/docs> · `GET /api/health` · `POST /api/analyze` ·
`POST /api/recipes` · `GET /api/demo` · `GET /api/evals` · `GET /api/queue`.

## Idiomas (es / en)

El front está en **español e inglés** con rutas por idioma: `/es/...` y `/en/...`.

- `src/proxy.ts` redirige las rutas sin idioma (`/`, `/app`) usando la cookie
  `NEXT_LOCALE` (la elección del selector ES/EN del header), luego `Accept-Language`
  y, por defecto, español.
- Diccionarios tipados en `src/i18n/dictionaries/{es,en}.ts`: `en` debe tener la
  misma forma que `es`, o TypeScript falla. Se cargan en el servidor con
  `getDictionary(lang)` y llegan al cliente con `I18nProvider` / `useI18n()`.
- Todas las páginas se prerenderizan para ambos idiomas (`generateStaticParams`),
  con `<html lang>`, metadatos, `hreflang`, imagen OG y sitemap por idioma.
- Los errores de la API se traducen en el cliente por código HTTP (el `detail` del
  backend sigue en español).
- **Limitación:** los prompts, la normalización y las reglas de dieta del backend
  están en español, así que los ingredientes detectados y las recetas generadas
  salen en español también en `/en`. La UI lo avisa.

## Despliegue

- **Frontend → Vercel**: Root Directory `frontend`, variable `NEXT_PUBLIC_API_URL`.
- **API + Redis → Dokploy** (`docker-compose.yml`): Compose desde GitHub, variables
  de entorno, dominio hacia el servicio `api`, puerto 8000.
- **Mac ↔ VPS → Tailscale**: Tailscale en el host del VPS y
  `OLLAMA_URL=http://<IP 100.x del Mac>:11434`. Una ACL deja que solo el VPS llegue
  al puerto 11434.

Guías paso a paso: [`docs/dokploy.md`](docs/dokploy.md) y [`docs/mac-setup.md`](docs/mac-setup.md).

## Estructura

```
backend/    FastAPI · app/{llm,services} · tests/ (60 tests, sin Ollama) · Dockerfile multi-stage
frontend/   Next.js 16 App Router · Tailwind 4 · Radix · Framer Motion · e2e/ (Playwright)
evals/      dataset/ (sintético + tus fotos) · run_eval.py · results/
docs/       arquitectura, setup del Mac, Dokploy, capturas
scripts/    doctor.sh · setup-mac.sh
docker-compose.yml       producción (api + redis)
docker-compose.dev.yml   local (api + redis + frontend con hot reload)
```

## Limitaciones honestas

- **El Mac debe estar encendido** y conectado a Tailscale. Si se duerme, la app
  pasa a modo demo.
- **Capacidad mínima.** Una inferencia a la vez, de 10 a 30 s cada una. Con más
  de 3 personas esperando, la API responde 429. Es un portafolio, no un SaaS.
- **Los modelos pequeños se equivocan:** confunden alimentos parecidos, omiten
  cosas al fondo y a veces inventan. Por eso la lista es editable, los ítems de
  confianza baja se marcan y la validación de recetas no depende del LLM.
- **La validación de dieta detecta lo evidente** (pollo en una receta vegetariana,
  pasta en una sin gluten) por listas de palabras. No sustituye leer las etiquetas
  si tienes una alergia.
- **Los evals de visión actuales son sintéticos.** Los números con fotos reales
  serán más bajos.
- **La cola vive en memoria:** reiniciar la API la vacía y no escala
  horizontalmente sin moverla a Redis.

## Calidad

- Backend: 60 tests con pytest (normalización, validación, archivos inválidos y
  enormes, rate limit, cola llena → 429, LLM caído → 503 con `demo_available`,
  cliente Ollama con `MockTransport`), Ruff y mypy en modo `strict`.
- Frontend: ESLint, TypeScript, build estático y e2e de Playwright en escritorio y
  móvil (flujo completo en modo mock, demo, 404 y pruebas de i18n: redirección por
  `Accept-Language`, selector de idioma y flujo en inglés).
- CI en GitHub Actions: `.github/workflows/ci.yml`.
- Accesibilidad: foco visible, navegación por teclado (combobox con flechas,
  stepper, sheet), `aria-*`, `prefers-reduced-motion`, contraste AA en ambos temas.
