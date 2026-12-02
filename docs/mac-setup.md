# Mac as the model server

The Mac runs Ollama. The VPS reaches it over Tailscale; the browser never does.

## 1. Ollama and models

```bash
brew install ollama        # or the app from https://ollama.com/download
make models                # ollama pull qwen3-vl:4b-instruct && ollama pull qwen2.5:3b
make doctor
```

> **About `qwen2.5vl:3b`:** the tag exists in the Ollama library, but Ollama 0.40.x
> (`llama-server` engine) fails to load it with
> `unknown model architecture: 'qwen25vl'`. The default is therefore
> `qwen3-vl:4b-instruct` (3.3 GB, similar RAM). On 8 GB machines use
> `VISION_MODEL=qwen3-vl:2b-instruct` (1.9 GB). Use the `-instruct` variants; the
> `-thinking` ones emit long reasoning and are much slower.

Both models loaded take about 6 GB, comfortable on a 16 GB Mac.

## 2. Local development (`make dev`)

Docker Desktop and OrbStack resolve `host.docker.internal` to the Mac even when
Ollama only listens on `127.0.0.1`, so the defaults are enough:

```bash
ollama serve   # or open the app
make dev
```

With other runtimes (Colima, Docker on Linux), check reachability from a container:

```bash
docker run --rm --add-host=host.docker.internal:host-gateway curlimages/curl -s http://host.docker.internal:11434/api/version
```

## 3. Expose Ollama on the tailnet only (production)

```bash
make setup-mac
```

The relevant step is:

```bash
tailscale serve --bg --tcp 11434 tcp://127.0.0.1:11434
tailscale serve status
```

Ollama keeps listening on `127.0.0.1`, so it is never exposed on the local
network, and `make dev` keeps working. Tailscale forwards `100.x.y.z:11434` to it
for tailnet peers only, and the setting survives reboots. Disable it with
`tailscale serve --tcp=11434 off`.

Using an exit node on the Mac does not interfere; tailnet traffic is routed
directly.

## 4. Tailscale ACL: only the VPS reaches port 11434

In <https://login.tailscale.com/admin/acls>:

```jsonc
{
  "tagOwners": {
    "tag:nevera-vps": ["autogroup:admin"],
    "tag:nevera-mac": ["autogroup:admin"]
  },
  "grants": [
    { "src": ["tag:nevera-vps"], "dst": ["tag:nevera-mac"], "ip": ["tcp:11434"] },
    { "src": ["autogroup:member"], "dst": ["autogroup:self"], "ip": ["*"] }
  ]
}
```

Tag each machine from the admin console, or with
`tailscale up --advertise-tags=tag:nevera-mac` (Mac) and `tag:nevera-vps` (VPS).

## 5. Keep the Mac awake

```bash
sudo pmset -c sleep 0 displaysleep 10 disksleep 0 powernap 0
pmset -g
caffeinate -dimsu &   # temporary alternative without sudo
```

If the Mac sleeps anyway, the API returns `503` with `demo_available: true` and the
site offers the demo instead of breaking.
