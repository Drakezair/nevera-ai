# Mac como servidor de modelos

El Mac corre Ollama. El VPS le habla por Tailscale; el navegador nunca.

## 1. Ollama y modelos

```bash
brew install ollama        # o la app de https://ollama.com/download
make models                # ollama pull qwen3-vl:4b-instruct && ollama pull qwen2.5:3b
make doctor
```

> **Sobre `qwen2.5vl:3b`:** el tag existe en la librería de Ollama, pero en Ollama
> 0.40.x (motor `llama-server`) falla al cargar con
> `unknown model architecture: 'qwen25vl'`. Por eso el default es
> `qwen3-vl:4b-instruct` (3.3 GB, mismo orden de RAM). Con 8 GB de RAM usa
> `VISION_MODEL=qwen3-vl:2b-instruct` (1.9 GB). Usa las variantes `-instruct`:
> las `-thinking` generan razonamiento largo y son mucho más lentas.

Memoria aproximada con ambos modelos cargados: ~6 GB. En un Mac de 16 GB va holgado.

## 2. Desarrollo local (`make dev`)

Docker Desktop y OrbStack resuelven `host.docker.internal` hacia el Mac **incluso
si Ollama solo escucha en `127.0.0.1`**, así que con la configuración por defecto
basta con:

```bash
ollama serve   # o abre la app
make dev
```

Si usas otro runtime (Colima, Docker en Linux) y el contenedor no llega:

```bash
# opción A: que Ollama escuche en todas las interfaces (solo en redes de confianza)
launchctl setenv OLLAMA_HOST "0.0.0.0:11434" && osascript -e 'quit app "Ollama"' && open -a Ollama
# opción B (Homebrew): OLLAMA_HOST=0.0.0.0:11434 ollama serve
# comprobar desde un contenedor:
docker run --rm --add-host=host.docker.internal:host-gateway curlimages/curl -s http://host.docker.internal:11434/api/version
```

## 3. Exponer Ollama solo en Tailscale (producción)

```bash
make setup-mac
```

El script hace lo siguiente (puedes hacerlo a mano):

```bash
TS_IP=$(tailscale ip -4)                       # 100.x.y.z
launchctl setenv OLLAMA_HOST "$TS_IP:11434"    # escucha SOLO en la interfaz de Tailscale
osascript -e 'quit app "Ollama"'; open -a Ollama
curl http://$TS_IP:11434/api/version           # desde el Mac
```

`launchctl setenv` se pierde al reiniciar. Para hacerlo permanente crea
`~/Library/LaunchAgents/com.nevera.ollama-env.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.nevera.ollama-env</string>
  <key>ProgramArguments</key>
  <array><string>/bin/sh</string><string>-c</string>
    <string>launchctl setenv OLLAMA_HOST "$(/Applications/Tailscale.app/Contents/MacOS/Tailscale ip -4):11434"</string></array>
  <key>RunAtLoad</key><true/>
</dict></plist>
```

```bash
launchctl load ~/Library/LaunchAgents/com.nevera.ollama-env.plist
```

> Si Ollama escucha solo en la IP de Tailscale, `make dev` ya no lo alcanza por
> `host.docker.internal`. Usa `OLLAMA_URL=http://100.x.y.z:11434 make dev`.

## 4. ACL de Tailscale: solo el VPS llega al 11434

En <https://login.tailscale.com/admin/acls>:

```jsonc
{
  "tagOwners": {
    "tag:nevera-vps": ["autogroup:admin"],
    "tag:nevera-mac": ["autogroup:admin"]
  },
  "grants": [
    // el VPS puede llegar SOLO al puerto de Ollama del Mac
    { "src": ["tag:nevera-vps"], "dst": ["tag:nevera-mac"], "ip": ["tcp:11434"] },
    // tus dispositivos personales siguen viéndose entre sí
    { "src": ["autogroup:member"], "dst": ["autogroup:self"], "ip": ["*"] }
  ]
}
```

Etiqueta cada máquina (`tailscale up --advertise-tags=tag:nevera-mac` en el Mac,
`tag:nevera-vps` en el VPS) o desde la consola web.

## 5. Que el Mac no se duerma

```bash
sudo pmset -c sleep 0 displaysleep 10 disksleep 0 powernap 0   # enchufado: nunca dormir el sistema
pmset -g                                                       # comprobar
caffeinate -dimsu &                                            # alternativa temporal sin sudo
```

Si el Mac se duerme igualmente, la API responde `503` con `demo_available: true`
y la web ofrece la demo: nada se rompe.
