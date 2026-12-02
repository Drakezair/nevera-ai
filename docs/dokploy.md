# Despliegue: Vercel + Dokploy + Tailscale

```
Navegador ──HTTPS──> Vercel (Next.js estático)
Navegador ──HTTPS──> api.tu-dominio.com (Traefik/Dokploy) ──> api:8000 ──Tailscale──> Mac:11434
```

## 1. Tailscale en el VPS (recomendado: en el host)

Instalarlo en el **host** es lo más fiable: los contenedores salen por la red del
host, que ya tiene ruta a `100.64.0.0/10`, y no dependes de MagicDNS dentro de
Docker (por eso se usa la **IP 100.x** del Mac, no su nombre).

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up --advertise-tags=tag:nevera-vps
tailscale status                         # debe aparecer el Mac
curl http://100.x.y.z:11434/api/version  # IP del Mac
# desde un contenedor (lo que hará la API):
docker run --rm curlimages/curl -s -m 5 http://100.x.y.z:11434/api/tags
```

Si el último comando falla pero el anterior funciona, revisa que el firewall del
host (ufw) permita el reenvío desde `docker0` hacia `tailscale0`.

### Alternativa: Tailscale como contenedor

`docker-compose.yml` incluye un servicio `tailscale` bajo el perfil `tailscale`.
Para usarlo, define `TS_AUTHKEY` (clave reusable con tag `tag:nevera-vps`), activa
el perfil y añade al servicio `api` `network_mode: service:tailscale` (y quita
`expose`, que pasa a declararse en `tailscale`). Es más frágil con Traefik, por eso
no es la opción por defecto.

## 2. Dokploy paso a paso

1. **Crear proyecto** → *Create Project* → `nevera-ai`.
2. **Añadir servicio** → *Compose* → origen **GitHub**, elige el repo y la rama
   `main`. *Compose Path*: `./docker-compose.yml`. Tipo: `docker-compose`.
3. **Environment** → pega las variables (ver `.env.example`):
   ```env
   LLM_MODE=ollama
   OLLAMA_URL=http://100.x.y.z:11434
   VISION_MODEL=qwen3-vl:4b-instruct
   TEXT_MODEL=qwen2.5:3b
   ALLOWED_ORIGINS=https://nevera-ai.vercel.app
   RATE_LIMIT_PER_HOUR=20
   MAX_CONCURRENT=1
   MAX_QUEUE=3
   TRUSTED_PROXY_HOPS=1
   ```
4. **Domains** → *Add Domain* → host `api.tu-dominio.com` (registro A hacia el VPS),
   **Service name** `api`, **Container port** `8000`, HTTPS activado con
   Let's Encrypt. Dokploy genera las labels de Traefik; por eso el compose no las trae.
5. **Deploy**. En *Logs* verás el arranque en JSON (`"msg": "startup"`).
6. Comprueba:
   ```bash
   curl https://api.tu-dominio.com/api/health
   # {"status":"ok","llm":{"status":"up",...},"redis":"up",...}
   ```
7. (Opcional) *Auto Deploy* con webhook de GitHub en cada push.

Notas:
- Redis no publica puertos y persiste en el volumen `redis-data`.
- Límites de memoria: API 384 MB, Redis 96 MB (en `deploy.resources.limits`).
- La imagen se construye desde la raíz del repo e incluye `evals/results/`: haz
  commit de nuevos resultados y vuelve a desplegar para verlos en `/evals`.

## 3. Vercel

1. *Add New Project* → importa el repo → **Root Directory: `frontend`**.
2. Framework: Next.js (autodetectado). Sin configuración extra.
3. Variables:
   - `NEXT_PUBLIC_API_URL=https://api.tu-dominio.com`
   - `NEXT_PUBLIC_SITE_URL=https://nevera-ai.vercel.app`
   - `NEXT_PUBLIC_REPO_URL=https://github.com/tu-usuario/nevera-ai`
4. Deploy. Añade el dominio final de Vercel a `ALLOWED_ORIGINS` en Dokploy.

El front llama directo a la API: no hay funciones serverless intermedias, así que
una inferencia de 30–60 s no choca con límites de tiempo de un proxy.
