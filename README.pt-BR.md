<p align="center">
  <img src="docs/images/logo.png" width="88" height="88" alt="Logo do v-browser" />
</p>

<h1 align="center">v-browser</h1>

<p align="center">
  Navegador nativo minimalista e ultrarrápido de 27 MB feito para agentes de IA, com MCP, delta snapshots e suporte completo a Shadow DOM.
</p>

<p align="center">
  <a href="README.md">Read in English</a> &nbsp;·&nbsp; <strong>Português (BR)</strong>
</p>

---

## Baixar v-browser

[macOS 15+ (Apple Silicon)](https://github.com/Emansecio/v-browser/releases/latest/download/v-browser-darwin-arm64.tar.gz) · [Linux x86-64 (v3, glibc 2.28+)](https://github.com/Emansecio/v-browser/releases/latest/download/v-browser-linux-x86_64.tar.gz) · [SHA-256](https://github.com/Emansecio/v-browser/releases/latest/download/SHA256SUMS.txt) · [Código-fonte (ZIP)](https://github.com/Emansecio/v-browser/archive/refs/heads/main.zip)

Extraia o arquivo e execute `./v-browser inspect https://example.com/`.

## Sobre o projeto

A maioria dos agentes de IA fica presa em uma escolha ruim: **Chrome / Playwright** consome **458 MB em disco e ~897 MB de RAM por página**, enquanto navegadores headless leves quebram assim que um site real usa SPAs, Shadow DOM, modais, popups ou loops de redirecionamento.

O **v-browser** resolve os dois lados. É um único executável nativo de **27 MB** escrito em **[Blood](https://github.com/anomalyco/blood)** sobre o [`blood-browser`](https://github.com/context-dot-dev/blood-browser) que carrega sites reais **3,3–5,1× mais rápido** que Chrome, Obscura e Crowser, pontuando **12/12** em armadilhas reais de agentes sem nenhum atalho de bloqueio de mídia.

<p align="center">
  <img src="docs/images/command-pill.png" width="210" alt="Pílula de comando MCP do v-browser" />
</p>

## Como funciona

<p align="center">
  <img src="docs/images/architecture-flow.png" width="760" alt="Arquitetura nativa de 5 etapas do v-browser para agentes de IA" />
</p>

- **AI Agent:** conecta nativamente via **MCP** (stdio ou Streamable HTTP), **CLI**, **CDP** (Playwright / Puppeteer) ou **WebDriver / BiDi**.
- **Snapshot & Act:** `snapshot` retorna URL, título, limites de scroll, modais, erros, iframes, refs `e1..eN` e Markdown em 1 chamada; `delta: true` reduz payloads seguintes em **91,9%** e `act` agrupa até 32 passos por turno.
- **Native Engine:** binário nativo único de 27 MB compilado com ThinLTO + PGO + ordenação de símbolos, workers persistentes aquecidos e liberação automática de RSS.
- **Real Web DOM:** lida automaticamente com hidratação de SPAs CSR, Shadow DOM aberto e fechado (`>>>`), iframes dinâmicos, alertas `beforeunload`, botões isca e loops de redirect.
- **Clean Output:** entrega Markdown limpo, telemetria JSON estruturada (`inspect` em **5,3 ms**), screenshots PNG ou PDFs com zero processos órfãos.

## Desempenho e memória

<p align="center">
  <img src="docs/images/performance-metrics.png" width="680" alt="Métricas medidas de velocidade na web real, memória e confiabilidade do v-browser" />
</p>

- **3,3–5,1× mais rápido na web real:** média de **298 ms** em 6 sites públicos reais com CSS, JS, imagens e fontes ativados (contra 996 ms no Chrome, 1.070 ms no Obscura e 1.515 ms no Crowser).
- **17× menor em disco e ~23× menos RAM:** binário de **26,9 MB** e mediana de **35 MB** de RAM com `--no-spare` (contra 458 MB em disco e 897 MB de RAM no Chrome), permitindo dezenas de agentes paralelos na mesma máquina.
- **12/12 em armadilhas de agentes:** detecção automática de loops, anúncio de abas popup, aviso de limite de scroll e ações em lote atômicas sem truques de bloqueio de mídia.
- **MCP sub-milissegundo e `inspect` em 5,3 ms:** `evaluate` em **0,17 ms**, `click` em **0,71 ms**, schema `--compact` de **2,7 KB** e inspeção CLI JSON em **5,3 ms**.

| Navegador | Disco | Web Real | RAM | JS + DOM | Armadilhas |
|---|---:|---:|---:|---:|---:|
| **v-browser** | **26,9 MB** | **298 ms** | **38,2 MB** | **40,1 ms** | **12 / 12** |
| blood-browser | 26,3 MB | 316 ms | 39,6 MB | 81,7 ms | 1 / 12 |
| Lightpanda | 74,5 MB | 298 ms | 31,9 MB | 108,4 ms | 5 / 12 |
| Obscura | 151,2 MB | 1.070 ms | 83,5 MB | 75,0 ms | 7 / 12 |
| Crowser | 65,2 MB | 1.515 ms | 81,7 MB | 117,5 ms | 4 / 12 |
| Chrome | 458,3 MB | 996 ms | 896,5 MB | 836,6 ms | — |

> Os dados brutos completos estão em [`bench/results/competitor_6browsers.json`](bench/results/competitor_6browsers.json), com detalhamento por site em [`AGENT_BROWSER.md`](AGENT_BROWSER.md).

## Recursos

Projetado tanto para agentes de código no dia a dia quanto para pipelines de segurança, proxy MITM e automação real, sem precisar instalar nenhum runtime de navegador externo.

<p align="center">
  <img src="docs/images/card-mcp.png" width="46%" alt="Recursos de Agent Loop e MCP do v-browser" />
  &nbsp;
  <img src="docs/images/card-security.png" width="46%" alt="Recursos de Proxy, Autenticação e Isolamento do v-browser" />
</p>

```bash
# Telemetria JSON single-shot em 5,3 ms (dialogs, console, rede, eval, guarda SSRF)
v-browser inspect https://example.com --no-private --init-script hook.js --script 'document.title'

# MCP atrás de proxy MITM local com CA customizada e script preload
v-browser mcp --proxy-server http://127.0.0.1:8799 --ca-cert ./mitm-ca.pem --init-script ./hook.js

# Extração direta para Markdown, screenshot PNG ou PDF
v-browser markdown https://example.com
v-browser screenshot https://example.com -o page.png
v-browser pdf https://example.com -o page.pdf

# Servidores de protocolo: HTTP MCP, CDP (Playwright/Puppeteer) e WebDriver/BiDi
v-browser serve --mcp --port 9222
v-browser serve --cdp --port 9222
v-browser serve --webdriver --port 4444
```

<details>
<summary><strong>Conectar no Claude Code, Codex, Cursor ou VS Code</strong></summary>

```bash
# Claude Code — uso diário (perfil criptografado no Keychain + bloqueio de 72 rastreadores)
claude mcp add v-browser -- ~/.local/bin/v-browser mcp \
  --profile ~/.v-browser-profile --profile-encrypt --block-trackers

# Claude Code — modo ultraleve para LLMs menores/locais (11 tools, 2,7 KB, ~35 MB RAM)
claude mcp add v-browser -- ~/.local/bin/v-browser mcp --compact --no-spare

# Codex
codex mcp add v-browser -- ~/.local/bin/v-browser mcp

# Opcional: instalar a skill nativa para o agente
cp -r skills/v-browser ~/.claude/skills/v-browser   # ou ~/.codex/skills/v-browser
```

Cursor / VS Code (`mcp.json`):

```json
{
  "mcpServers": {
    "v-browser": {
      "command": "/Users/VOCE/.local/bin/v-browser",
      "args": ["mcp", "--profile", "/Users/VOCE/.v-browser-profile", "--profile-encrypt", "--block-trackers"]
    }
  }
}
```

</details>

<details>
<summary><strong>Exemplos de chamadas MCP (<code>snapshot</code>, <code>act</code>, Shadow DOM, <code>storage_state</code>, <code>evaluate</code> isolado)</strong></summary>

```json
// Orientação em 1 chamada, depois delta diff (-91,9% tokens) nos turnos seguintes
{ "name": "snapshot", "arguments": {} }
{ "name": "snapshot", "arguments": { "delta": true } }

// Executar múltiplos passos em 1 único RPC
{
  "name": "act",
  "arguments": {
    "steps": [
      { "action": "fill", "selector": "#email", "value": "voce@example.com" },
      { "action": "click", "selector": "button[type=submit]" },
      { "action": "wait", "selector": ".dashboard" }
    ],
    "snapshot": true
  }
}

// Atravessar Shadow DOM aberto ou fechado (>>>) e iframes dinâmicos
{ "name": "click", "arguments": { "selector": "#outer >>> #inner >>> button.go" } }
{ "name": "fill", "arguments": { "frame": 1, "selector": "#code", "value": "123456" } }

// Hidratar cookies HttpOnly + localStorage ANTES do goto (formato Playwright storageState)
{ "name": "storage_state", "arguments": { "action": "set", "path": "./auth-state.json" } }
{ "name": "storage_state", "arguments": { "action": "get" } }

// Rodar JS em mundo isolado (imune a overrides da página)
{ "name": "evaluate", "arguments": { "isolated": true, "expression": "document.title" } }
```

</details>

> Guia operacional para agentes: [`AGENTS.md`](AGENTS.md) · [`skills/v-browser/SKILL.md`](skills/v-browser/SKILL.md) · [`docs/MCP.md`](docs/MCP.md)

## Estrutura do código

- `pkg/app/`: CLI, servidor MCP stdio e Streamable HTTP, pontes CDP/WebDriver, ferramentas `snapshot`/`act`/`inspect` e pool de workers persistentes.
- `pkg/engine/`: motor nativo de HTML, CSS, layout, JS, Shadow DOM, iframes e renderização escrito em Blood.
- `pkg/net/` e `pkg/netio/`: rede HTTP/TLS assíncrona, DNS dual-stack, CA customizada, proxy MITM, guarda SSRF e bloqueio de rastreadores.
- `bench/pgo/` e `tools/order/`: pipeline de compilação ThinLTO + PGO + ordenação de símbolos com IR-replay (Pass 1 12×–310× mais rápido, retreino zero-Blood na mesma árvore e no-op em ~1s).
- `skills/v-browser/`: skill pronta para instalar em agentes de IA com as melhores práticas de delta snapshots, lotes `act` e Shadow DOM.
- `tests/`: suítes end-to-end de smoke, protocolo MCP, serviço warm, estresse na web real e resiliência agêntica.

## Compilação e instalação (macOS e Linux)

Requer macOS 15+ Apple Silicon ou Linux (`x86_64` / `arm64`) com Clang 16+ (e `lld` no Linux). O instalador baixa e configura a toolchain Blood automaticamente na primeira execução.

```bash
git clone https://github.com/Emansecio/v-browser.git
cd v-browser

# Binário pré-compilado (~3s; faz fallback automático para build local rápido)
./scripts/install-macos.sh --download --register-mcp

# Velocidade máxima ThinLTO + PGO (~1s em no-op, 1 passada reutilizando .profdata ou 2 passadas rápidas)
./scripts/install-macos.sh --pgo --register-mcp

# Forçar novo treino PGO (IR-replay zero-Blood quando a árvore já está capturada)
./scripts/install-macos.sh --pgo-retrain --register-mcp

# Build release rápido (--opt 2, sem LTO) ou loop de desenvolvimento incremental (--opt 1)
./scripts/install-macos.sh --fast-build
./scripts/install-macos.sh --dev
```

## Auditoria e verificação

Sem bloqueio oculto de mídia, sem cortes artificiais de carregamento e com zero linhas alteradas na lógica de carregamento/settle upstream (`pkg/engine/web/page*.blood`). Todo número pode ser auditado localmente:

```bash
# 1. Confirmar zero linhas alteradas no carregamento / settle (vs base upstream 5be02c6)
git diff --stat 5be02c6..HEAD -- \
  pkg/engine/web/page.blood \
  pkg/engine/web/page_settle.blood \
  pkg/engine/web/page_tasks.blood

# 2. Rodar o gate completo de verificação end-to-end (135 / 135)
node tests/smoke/smoke.mjs ./out/agent-browser --js                  # 50/50
python3 tests/agent/hunt_capabilities_bench.py ./out/agent-browser   #  8/8
python3 tests/agent/features_bench.py ./out/agent-browser            # 11/11
python3 tests/agent/real_web_stress_bench.py ./out/agent-browser     # 39/39
python3 tests/agent/agentic_resilience_bench.py ./out/agent-browser  # 14/14
python3 tests/agent/reliability_bench.py ~/.local/bin/blood-browser ./out/agent-browser  # 13/13
```

Notas aprofundadas de engenharia estão em [`AGENT_BROWSER.md`](AGENT_BROWSER.md), tokens visuais em [`DESIGN.md`](DESIGN.md) e referências de protocolo em [`docs/`](docs/).

## Licença

MIT, veja [LICENSE](LICENSE). Construído sobre o [`blood-browser`](https://github.com/context-dot-dev/blood-browser) da [Context.dev](https://context.dev).
