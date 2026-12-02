# Deployment: Vercel + Dokploy + Tailscale

```
Browser ──HTTPS──> Vercel (static Next.js)
Browser ──HTTPS──> api.example.com (Traefik/Dokploy) ──> api:8000 ──Tailscale──> Mac:11434
```

## 1. Tailscale on the VPS host

Installing it on the host is the most reliable option: containers egress through
the host network, which already routes `100.64.0.0/10`, and nothing depends on
MagicDNS inside Docker (use the Mac's 100.x IP, not its name).

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up --hostname=nevera-vps --advertise-tags=tag:nevera-vps
tailscale status                         # the Mac must be listed
curl http://100.x.y.z:11434/api/version  # Mac IP
docker run --rm curlimages/curl -s -m 5 http://100.x.y.z:11434/api/tags
```

If the last command fails while the previous one works, check that the host
firewall (ufw) allows forwarding from `docker0` to `tailscale0`.

### Alternative: Tailscale as a container

`docker-compose.yml` has a `tailscale` service under the `tailscale` profile. Set
`TS_AUTHKEY` (reusable key tagged `tag:nevera-vps`), enable the profile and give
`api` `network_mode: service:tailscale` (moving `expose` to `tailscale`). It is
more fragile with Traefik, so it is not the default.

## 2. Dokploy

1. **Create Project** → `nevera-ai`.
2. **Create Service** → **Compose** → provider **GitHub**, repo and branch `main`,
   compose path `./docker-compose.yml`.
3. **Environment** (see `.env.example`):
   ```env
   LLM_MODE=ollama
   OLLAMA_URL=http://100.x.y.z:11434
   VISION_MODEL=nevera-vision:4b   # or qwen3-vl:4b-instruct; run `make pull-model` on the Mac first
   TEXT_MODEL=qwen2.5:3b
   ALLOWED_ORIGINS=https://neveraai.example.com
   RATE_LIMIT_PER_HOUR=20
   TRUSTED_PROXY_HOPS=1
   ```
   Keep **Create Environment File** enabled so compose interpolation sees them.
4. **Domains** → host `api.example.com` (A record to the VPS), service name `api`
   (type it manually if the list is empty before the first deploy), container port
   `8000`, HTTPS with Let's Encrypt. Dokploy generates the Traefik labels, which is
   why the compose file has none.
5. **Deploy**, then:
   ```bash
   curl https://api.example.com/api/health
   # {"status":"ok","llm":{"status":"up",...},"redis":"up",...}
   ```
6. Autodeploy on push is enabled by default for GitHub sources.

Notes:
- Redis publishes no ports and persists to the `redis-data` volume.
- Memory limits: API 384 MB, Redis 96 MB (`deploy.resources.limits`).
- The image is built from the repo root and includes `evals/results/`; commit new
  results and redeploy to show them on `/evals`.

## 3. Vercel

1. **Add New Project** → import the repo → **Import single project** for
   `frontend` (root directory `frontend`, Next.js preset).
2. Environment variables:
   - `NEXT_PUBLIC_API_URL=https://api.example.com`
   - `NEXT_PUBLIC_SITE_URL=https://neveraai.example.com`
   - `NEXT_PUBLIC_REPO_URL=https://github.com/you/nevera-ai`
3. Deploy, then **Settings → Domains** → add the custom domain.

The frontend calls the API directly, with no serverless function in between, so a
30–60 s inference never hits a proxy timeout.

## 4. DNS

| Name | Type | Value |
|---|---|---|
| `neveraai` | CNAME | `cname.vercel-dns.com` |
| `api.neveraai` | A | VPS public IP |
