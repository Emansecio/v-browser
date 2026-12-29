# v-browser

<p align="center">
  <b>Um navegador completo de 26 MB feito para agentes de IA.</b><br>
  Sem Chromium. Sem Electron. Com servidor MCP nativo, <b>12/12 em assertividade agêntica</b> e suporte de primeira classe para <b>macOS Apple Silicon</b>.
</p>

<p align="center">
  <a href="LICENSE"><img alt="Licença MIT" src="https://img.shields.io/badge/license-MIT-blue.svg"></a>
  <a href="#instalação-rápida"><img alt="macOS Apple Silicon & Linux" src="https://img.shields.io/badge/platform-macOS%20Apple%20Silicon%20%7C%20Linux-black.svg"></a>
  <a href="#comparativo-lado-a-lado-6-browsers"><img alt="Assertividade Agêntica 12/12" src="https://img.shields.io/badge/assertividade%20agêntica-12%2F12%20(100%25)-brightgreen.svg"></a>
  <a href="#garantia-de-honestidade-e-auditoria"><img alt="Zero Atalhos" src="https://img.shields.io/badge/mídia%20e%20settle-100%25%20íntegros-success.svg"></a>
</p>

<p align="center">
  <a href="#apresentação-visual-e-gráficos-25d-parallax">Apresentação &amp; Gráficos</a> ·
  <a href="#por-que-o-v-browser-existe">Por que existe?</a> ·
  <a href="#comparativo-lado-a-lado-6-browsers">Comparativo (6 Browsers)</a> ·
  <a href="#como-funciona-por-baixo-dos-panos">Como funciona</a> ·
  <a href="#instalação-rápida">Instalação</a> ·
  <a href="#uso-no-dia-a-dia-cli-e-agentes-de-ia">Uso com IA (MCP)</a> ·
  <a href="#garantia-de-honestidade-e-auditoria">Auditoria</a>
</p>

---

## Apresentação Visual e Gráficos (2.5D Parallax)

> Construída com o pipeline [`nano-banana-parallax`](https://github.com/google-gemini/demolab/tree/main/skills/nano-banana-parallax) (3 planos reais `z-scene` + `z-mid` + `z-near`, transições físicas de 1 via e QA WCAG 2.1 **12/12 aprovado**). Para abrir a versão interativa com scroll 2.5D e modais de tabela/instalação: `npx serve showcase/v-browser-parallax` (arquivos em [`showcase/v-browser-parallax/`](showcase/v-browser-parallax/)).

<p align="center">
  <img src="showcase/v-browser-parallax/slides/01-capa.webp" alt="v-browser — 26,6 MB nativo, 12/12 assertividade agêntica, 5,1x mais rápido na web real" width="100%" />
</p>

<p align="center">
  <img src="showcase/v-browser-parallax/slides/02-velocidade.webp" alt="Comparativo de velocidade: 6 sites reais (1,79 s vs Crowser 9,09 s, Obscura 6,42 s, Chrome 5,98 s) e motor JS+CSSOM+DOM (33 ms)" width="100%" />
</p>

<p align="center">
  <img src="showcase/v-browser-parallax/slides/03-assertividade.webp" alt="Comparativo de assertividade agêntica: v-browser 12/12 (100%) vs Obscura 7/12, Lightpanda 5/12, Crowser 4/12 e Blood stock 1/12" width="100%" />
</p>

<p align="center">
  <img src="showcase/v-browser-parallax/slides/04-memoria-tokens.webp" alt="Comparativo de binário no disco (26,6 MB), RAM em sessão MCP (31,2 MB --no-spare) e catálogo MCP (2,6 KB --compact / -91,9% snapshot delta)" width="100%" />
</p>

<p align="center">
  <img src="showcase/v-browser-parallax/slides/05-macos-apple-silicon.webp" alt="Acelerações reais sobre o Blood stock: Paint dash20 9,61x, grid1500 5,80x, MCP tab churn 2,96x, DOM 5k 2,46x, Serve PNG 1,40x e -9,1 MB RAM" width="100%" />
</p>

---

## Por que o `v-browser` existe?

Quando você conecta um agente de IA (Claude Code, Codex, Cursor ou modelos locais) à web, normalmente cai em um de dois extremos:

1. **Chrome / Playwright**: funciona bem na web moderna, mas ocupa **~458 MB em disco**, consome **~850 MB de RAM** para abrir páginas simples e demora quase **1 segundo** só para subir.
2. **Navegadores headless minimalistas**: são pequenos e rápidos em HTML estático, mas deixam o agente **preso em loops** quando encontram botões invisíveis, SPAs que carregam via JavaScript, iframes dinâmicos, Shadow DOM, alertas de `beforeunload`, trackers que nunca terminam ou redirecionamentos infinitos.

O **`v-browser`** (construído sobre o motor nativo em [Blood](https://blood-lang.org) do `blood-browser`) resolve os dois lados ao mesmo tempo:

- **Leve e instantâneo**: binário único de **26,6 MB**, abre páginas em milissegundos e roda sessões MCP completas em **31 MB de RAM** (`--no-spare`).
- **Feito para agentes não travarem**: **12/12 (100%)** em cenários reais de armadilhas web, economizando até **91,9% dos tokens** de snapshot com `snapshot({ delta: true })` e executando fluxos de formulário inteiros em **1 única chamada** com `act`.
- **100% honesto**: **zero bloqueio de imagens/CSS/fontes** e **zero cortes no settle da página** para inflar benchmark.

---

## Comparativo Lado a Lado (6 Browsers)

Todos os 6 navegadores abaixo foram testados **na mesma máquina**, rodando os mesmos arquivos locais, os mesmos 6 sites reais ao vivo e a mesma bateria de 12 cenários de assertividade via MCP. Os dados brutos completos estão em [`bench/results/competitor_6browsers.json`](bench/results/competitor_6browsers.json).

### 1. Resumo Geral

| Navegador | Motor / Stack | Tamanho em Disco | Assertividade Agêntica | 6 Sites Reais (Total) | JS + DOM (`check=42313`) | Catálogo MCP (`tools/list`) | RAM Sessão MCP |
| --- | --- | ---: | :---: | ---: | ---: | ---: | ---: |
| **`v-browser`** | **Blood nativo (ThinLTO+PGO)** | **26,6 MB** | **12/12 (100%)** | **1.787,7 ms** | **40,1 ms** *(33,0 ms solo)* | **12,3 KB** *(2,6 KB `--compact`)* | **31,2 MB** (`--no-spare`) · 61,4 MB padrão |
| **Blood Browser** `v0.1.1` | Blood nativo (stock) | 26,3 MB | 1/12 (8%) | 1.893,4 ms | 81,7 ms | 19,6 KB | 40,7 MB |
| **Crowser** `v0.3.0` | Rust + Boa JS | 65,2 MB *(2,4×)* | 4/12 (33%) | 9.088,8 ms *(5,1×)* | 117,5 ms *(2,9×)* | 19,6 KB | 55,5 MB |
| **Obscura** `v0.3.0` | Rust + V8 | 151,2 MB *(5,7×)* | 7/12 (58%) | 6.421,2 ms *(3,6×)* | 75,0 ms *(1,9×)* | 13,3 KB *(3,2 KB `--slim`)* | 73,2 MB |
| **Lightpanda** `v1.0.11` | Zig + V8 | 74,5 MB *(2,8×)* | 5/12 (42%) | 1.786,0 ms* | 108,4 ms *(2,7×)* | 48,9 KB *(4,0×)* | 29,6 MB |
| **Chrome** `158` | Chromium / Blink + V8 | 458,3 MB *(17,2×)* | — *(sem MCP nativo)* | 5.976,8 ms *(3,3×)* | 836,6 ms *(20,9×)* | — | ~850 MB / página |

> **Leitura rápida:** O `v-browser` é **5,1× mais rápido** que o Crowser, **3,6× mais rápido** que o Obscura e **3,3× mais rápido** que o Chrome na web real — ao mesmo tempo em que é o **único** a gabaritar os **12/12** cenários agênticos com o menor catálogo MCP do comparativo.

---

### 2. Assertividade Agêntica — Por que o Agente Não Trava no `v-browser`

Testamos 12 armadilhas comuns onde agentes de IA costumam falhar, clicar no elemento errado ou entrar em loop infinito:

| # | Cenário Real (Armadilha Web) | `v-browser` | Obscura | Lightpanda | Crowser | Blood Stock | O que isso evita na prática |
| :-: | --- | :---: | :---: | :---: | :---: | :---: | --- |
| 1 | **Auto-wait assíncrono (SPA)** | ✅ | ❌ | ❌ | ❌ | ❌ | Agente espera o botão aparecer em vez de falhar na hora |
| 2 | **Ignorar botões desabilitados / 0×0** | ✅ | ❌ | ❌ | ❌ | ❌ | Não clica em cópias ocultas ou inativas do mesmo seletor |
| 3 | **Clique em ícone `<svg>` dentro de botão** | ✅ | ✅ | ✅ | ✅ | ✅ | Sobe do SVG para o botão clicável pai |
| 4 | **Escapar de `beforeunload`** | ✅ | ✅ | ✅ | ✅ | ❌ | Não fica preso em popups de "Tem certeza que quer sair?" |
| 5 | **Subrecurso/tracker pendurado** | ✅ | ✅ | ✅ | ✅ | ❌ | Um pixel travado não congela a aba para sempre |
| 6 | **Quebrar loop de redirect JS/meta** | ✅ | ❌ | ❌ | ✅ | ❌ | Para redirecionamentos infinitos em 4 hits sem matar a aba |
| 7 | **Avisar nova aba (`target="_blank"`)** | ✅ | ❌ | ✅ | ❌ | ❌ | Informa o agente que um clique abriu outra aba/popup |
| 8 | **Detectar clique morto (anti-loop)** | ✅ | ❌ | ❌ | ❌ | ❌ | Avisa que o clique não mudou nada e alerta loop na 2ª tentativa |
| 9 | **Aviso de limite de scroll** | ✅ | ✅ | ❌ | ❌ | ❌ | Mostra `(max 1600)` e avisa quando já chegou ao fim da página |
| 10 | **Orientação em 1 chamada (`snapshot`)** | ✅ | ✅ | ✅ | ❌ | ❌ | Entrega texto + refs interativos + contexto em 1 único turno |
| 11 | **Diagnóstico (`console` + HTTP 500)** | ✅ | ✅ | ❌ | ❌ | ❌ | Agente enxerga erros de JS e falhas de API sem adivinhar |
| 12 | **Lote atômico (`act`)** | ✅ | ✅ | ❌ | ❌ | ❌ | Preenche e envia formulários inteiros em 1 único RPC |
| | **Placar Final** | **12 / 12** | **7 / 12** | **5 / 12** | **4 / 12** | **1 / 12** | |

---

### 3. Web Real (6 Sites ao Vivo, Intercalados, 3 Rodadas)

Carregamento real com CSS, JavaScript e subrecursos padrão (mediana de 3 execuções intercaladas):

| Site Real | `v-browser` | Blood Stock | Crowser | Obscura | Lightpanda* | Chrome 158 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `example.com` | **86,3 ms** / **18,5 MB** | 78,4 ms / 20,1 MB | 184,9 ms / 35,0 MB | 99,9 ms / 35,2 MB | 158,2 ms / 24,8 MB | 804,2 ms / 861,7 MB |
| `news.ycombinator.com` | **272,0 ms** / **19,6 MB** | 270,8 ms / 23,2 MB | 948,0 ms / 48,4 MB | 483,2 ms / 43,1 MB | 341,1 ms / 24,5 MB | 963,2 ms / 868,8 MB |
| `www.rust-lang.org` | **125,7 ms** / **25,8 MB** | 124,7 ms / 27,7 MB | 480,3 ms / 63,0 MB | 313,7 ms / 63,4 MB | 196,3 ms / 25,7 MB | 942,3 ms / 882,6 MB |
| `wikipedia.org/.../Web_browser` | **536,7 ms** / 106,9 MB | 570,6 ms / 108,7 MB | 2.452,6 ms / 158,1 MB | 2.738,6 ms / 169,5 MB | 320,6 ms* / 38,0 MB | 1.044,0 ms / 922,9 MB |
| `developer.mozilla.org/.../JavaScript` | **349,5 ms** / **50,7 MB** | 372,7 ms / 51,6 MB | 1.905,0 ms / 100,4 MB | 1.379,0 ms / 103,5 MB | 228,7 ms* / 50,8 MB | 984,3 ms / 910,3 MB |
| `react.dev` | **417,5 ms** / 95,7 MB | 476,2 ms / 96,5 MB | 3.118,0 ms / 140,5 MB | 1.406,8 ms / 144,5 MB | 541,1 ms* / 61,1 MB | 1.238,8 ms / 931,8 MB |
| **Total (6 sites)** | **1.787,7 ms** | **1.893,4 ms** | **9.088,8 ms** | **6.421,2 ms** | **1.786,0 ms*** | **5.976,8 ms** |

---

### 4. CLI Local & Motor JS/CSSOM/DOM (Mediana de 5 Execuções a Frio)

| Teste Local | `v-browser` | Blood Stock | Crowser | Obscura | Lightpanda | Chrome 158 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `tiny_html` (HTML mínimo) | 10,4 ms / 10,1 MB | 9,7 ms / 10,7 MB | 9,9 ms / 9,9 MB | 24,5 ms / 26,9 MB | 88,7 ms / 20,9 MB | 777,0 ms / 829,1 MB |
| `article_md` (Artigo → Markdown) | **8,4 ms / 9,3 MB** | 10,0 ms / 10,8 MB | 31,1 ms / 23,8 MB | 31,9 ms / 34,1 MB | 89,3 ms / 21,9 MB | 816,5 ms / 848,7 MB |
| `large_dom_md` (DOM grande → MD) | 18,4 ms / **16,5 MB** | 16,0 ms / 16,8 MB | 31,2 ms / 32,2 MB | 83,8 ms / 54,1 MB | 102,7 ms / 21,9 MB | 810,3 ms / 879,9 MB |
| `spa_hydration` (SPA JS) | 16,7 ms / **9,0 MB** | 16,5 ms / 9,6 MB | 24,7 ms / 19,9 MB | 61,8 ms / 34,2 MB | ❌ FALHOU (0/5) | 736,6 ms / 839,6 MB |
| `article_png` (Screenshot PNG) | **23,9 ms / 22,1 MB** | 24,1 ms / 22,4 MB | 48,0 ms / 40,7 MB | 39,2 ms / 44,9 MB | 147,2 ms / 25,7 MB | 907,6 ms / 874,3 MB |
| **JS + CSSOM + DOM** (`check=42313`) | **40,1 ms / 24,6 MB** | 81,7 ms / 30,0 MB | 117,5 ms / 38,7 MB | 75,0 ms / 55,1 MB | 108,4 ms / 33,4 MB | 836,6 ms / 855,7 MB |

> Em benchmarks internos de renderização pesada vs Blood Stock (mesmos pixels, zero atalhos): **5,19× mais rápido** em dashboards com sombras/gradientes (`dash20`, `paint` **9,61×**), **2,33×** em CSS Grid de 1.500 cards (`grid1500`, `paint` **5,80×**), **1,40×** em `serve /v1/screenshot` com `-9,1 MB` de RAM e **1,29×** no `rows.html` de 80 mil nós DOM.

---

### 5. Sessão MCP: Latência e Economia de Tokens

| Métrica MCP | `v-browser` | Blood Stock | Crowser | Obscura | Lightpanda |
| --- | ---: | ---: | ---: | ---: | ---: |
| `tools/list` (catálogo completo) | **12.288 B** (29 tools) | 19.644 B (24) | 19.565 B (24) | 13.305 B (38) | 48.882 B (41) |
| `tools/list` (modo enxuto) | **2.571 B** (`--compact`, 11) | — | — | 3.188 B (`--slim`, 9) | — |
| `snapshot({ delta: true })` | **-91,9% bytes** *(2.064 → 164 B)* | — | — | — | — |
| Primeiro `goto` a frio (`cold_goto`) | **5,50 ms** | 8,05 ms | 37,71 ms | 26,70 ms | 5,78 ms |
| `goto` quente (`warm_goto`) | **1,49 ms** | 1,47 ms | 4,39 ms | 9,58 ms | 4,58 ms |
| `markdown` (400 elementos) | **0,55 ms** | 0,75 ms | 0,67 ms | 4,53 ms | 0,66 ms |
| `eval` (JS na página) | **0,16 ms** *(solo)* · 0,34 ms | 0,18 ms | 0,33 ms | 0,85 ms | 0,19 ms |
| `click` (página com controles) | **0,73 ms** *(solo, 1× hit-test)* | — | — | — | — |
| `screenshot` (1280×800 PNG) | **3,79 ms** *(solo)* · 5,53 ms | 3,99 ms | 18,43 ms | 9,87 ms | 19,79 ms |
| `tab_churn` (abrir + navegar + fechar) | **4,24 ms** | 7,87 ms | 10,06 ms | 19,99 ms | ❌ FALHOU |
| RAM da sessão MCP | **31,2 MB** (`--no-spare`) · 61,4 MB padrão | 40,7 MB | 55,5 MB | 73,2 MB | 29,6 MB |

### Notas Transparentes (Trade-offs Reais)

- **Lightpanda na Web Real (`*`):** no comando de dump/markdown, o Lightpanda não faz download de imagens, fontes nem roda layout visual completo — por isso fica mais rápido em páginas enormes de imagem como Wikipedia/MDN, mas falha em `spa_hydration` e `tab_churn`, além de levar **19,8 ms** no screenshot e entregar **5/12** em assertividade.
- **Crowser (Rust):** é um projeto excelente para cobertura de specs WPT, mas no uso real de agente demora **5,1× mais** na web real (9,1 s vs 1,8 s) e passa em **4/12** dos testes agênticos.
- **RAM no MCP (`padrão` vs `--no-spare`):** por padrão, o `v-browser` mantém **1 processo worker reserva aquecido** (61,4 MB total) para abrir/fechar abas até **2,9× mais rápido**. Se você preferir memória mínima (ideal para várias instâncias em paralelo), passe `--no-spare` e o consumo cai **-52%** para **31,2 MB**.

---

## Como Funciona por Baixo dos Panos

O ganho do `v-browser` não vem de nenhum truque: ele vem de melhorias estruturais em **5 pilares**:

1. **Motor JS, CSS, Layout e Paint otimizados de verdade**
   - **CSS em passada única** com índice de seletores plano e filtro Bloom no sujeito (evita re-parsear folhas 3× e reduz alocações por elemento).
   - **VM JavaScript mais enxuta**: strings ASCII com fast-path, cache de *shapes* de objetos/promises no `Realm`, inline cache (IC) de propriedades e coleta de lixo pré-podada.
   - **Raster, Paint e PNG acelerados**: sombras arredondadas com LUT simétrica (reduz ~100× chamadas de `sqrt`), blits SIMD, pulo de fases vazias de pintura e compressão PNG direto no buffer final (zero cópias).
2. **Menos Memória e Reaproveitamento Inteligente**
   - Banco de fontes do sistema (`FontDb`) mantido aquecido entre requisições no `serve`, descartando apenas as web fonts da página anterior.
   - Pool de workers configurável: modo padrão ultra-ágil ou `--no-spare` (~31 MB de RAM).
   - Conexões TLS/keep-alive reutilizadas sem vazar cookies ou cache entre sessões isoladas.
3. **Economia Máxima de Tokens e Turnos de LLM**
   - **`snapshot`**: junta título, URL, conteúdo legível, elementos clicáveis (`e1`, `e2`...), iframes, modais abertos e alertas de erro em **1 única chamada**.
   - **`snapshot({ delta: true })`**: devolve só o que mudou desde o último snapshot (**-91,9%** de bytes na rede e no contexto do modelo).
   - **`act`**: executa até 32 ações (`fill`, `click`, `press`, `wait`, `snapshot`) em **1 único RPC**, reduzindo até **6×** o número de idas e vindas do modelo.
   - **`--compact`**: reduz o catálogo MCP de 29 ferramentas (12,3 KB) para **11 ferramentas essenciais (2,6 KB)** — ótimo para modelos locais ou prompts curtos.
   - **Metadados MCP modernos**: todas as ferramentas trazem `annotations` (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`) e JSON Schema validado.
4. **Navegação Agêntica Blindada (Zero Loops + Web Moderna)**
   - **Auto-wait** cooperativo (espera elementos aparecerem em SPAs sem bloquear o processo).
   - **Shadow DOM (`>>>`)** e **iframes dinâmicos** com manifesto `Frames:` no `snapshot`, espera automática (`wait(frame=1)`), preenchimento, hover e envio de teclado (`press("Enter")`) direto no documento do iframe.
   - **Persistência de login (`--profile DIR`)**: salva e restaura cookies e `localStorage` entre reinícios do servidor MCP.
   - **Anti-loop integrado**: ignora botões invisíveis/desabilitados, escapa de `beforeunload`, quebra loops de redirect JS/meta, anuncia abas abertas por `target="_blank"`/`window.open` e alerta imediatamente quando um clique não muda o DOM ou o scroll chega ao fim.
   - **Tolerante a qualquer modelo de IA**: aceita aliases comuns (`css` → `selector`, `code`/`js`/`script` → `expression`, `text` → `value`, `"e5"` em `selector`) e converte números/booleanos enviados como texto.
5. **Suporte Nativo para macOS Apple Silicon (e Linux)**
   - Aumenta automaticamente o limite de arquivos abertos (`RLIMIT_NOFILE`: 256 → 10.240), evita processos órfãos via `getppid()`, mede pressão de CPU com APIs nativas do Darwin (`proc_pidinfo`), evita travamentos na varredura de fontes de rede (`/Network/Library/Fonts`) e faz assinatura ad-hoc (`codesign`) pronta para rodar.

---

## Instalação Rápida

### macOS (Apple Silicon — Recomendado)

```sh
git clone https://github.com/Emansecio/v-browser.git
cd v-browser

# Build rápido otimizado com ThinLTO (~26 MB)
./scripts/install-macos.sh

# Ou build máximo com ThinLTO + PGO + registro automático no Claude Code / Codex:
./scripts/install-macos.sh --pgo --register-mcp
```

O instalador baixa automaticamente a toolchain pinada do Blood, compila otimizado para a sua CPU (`BLOOD_CPU=native`), assina o binário para Apple Silicon e instala em `~/.local/bin/agent-browser`.

### Linux (x86_64 AVX2 ou Arm64)

```sh
git clone https://github.com/Emansecio/v-browser.git
cd v-browser

./install.sh toolchain
export PATH="$HOME/.blood/bin:$PATH"

# Opção 1: Build ThinLTO (rápido)
BLOOD_CPU=native BLOOD_LTO=thin BLOOD_DIRECT_LD=0 BLOOD_CC="$PWD/tools/order/clang" BLOOD_QUERY_V2_COLD=1 \
  blood build pkg/app --release --opt 3 -o out/agent-browser

# Opção 2: Build máximo ThinLTO + PGO
./bench/pgo/build.sh out/agent-browser
```

---

## Uso no Dia a Dia (CLI e Agentes de IA)

### 1. Conectando em Agentes de IA (MCP)

**Claude Code**
```sh
# Modo completo (29 tools, 12,3 KB)
claude mcp add v-browser -- ~/.local/bin/agent-browser mcp

# Modo compacto para economizar contexto (11 tools, 2,6 KB)
claude mcp add v-browser -- ~/.local/bin/agent-browser mcp --compact

# Com perfil persistente (mantém login/cookies) + modo baixa RAM (~31 MB)
claude mcp add v-browser -- ~/.local/bin/agent-browser mcp --profile ~/.v-browser-profile --no-spare
```

**Codex**
```sh
codex mcp add v-browser -- ~/.local/bin/agent-browser mcp
```

**Cursor / VS Code / qualquer cliente MCP (`mcp.json`)**
```json
{
  "mcpServers": {
    "v-browser": {
      "command": "/Users/SEU_USUARIO/.local/bin/agent-browser",
      "args": ["mcp", "--profile", "/Users/SEU_USUARIO/.v-browser-profile"]
    }
  }
}
```

**Servidor HTTP MCP (para agentes remotos ou pipelines)**
```sh
agent-browser serve --mcp --port 9222
```

#### Flags Úteis do Modo MCP

| Flag | O que faz | Quando usar |
| --- | --- | --- |
| `--compact` | Reduz o catálogo de 29 para 11 tools (2,6 KB) | Modelos menores/locais ou economia máxima de tokens |
| `--profile DIR` | Salva e restaura cookies e `localStorage` no disco | Uso diário mantendo logins entre sessões |
| `--profile-encrypt` | Criptografa o perfil em repouso (`VBP2` ChaCha20-Poly1305 + Keychain no macOS ou `VBROWSER_PROFILE_KEY`) | Proteger sessões logadas sem texto claro em disco |
| `--block-trackers` | Filtro `HostFilter` FNV-1a O(1) para 42 trackers comuns (0 ns desligado) | Privacidade e menos ruído de analytics em sites pesados |
| `--partition-storage` | Particiona cookies cross-site e `localStorage` de iframes por top-site | Isolamento contra rastreamento cross-site |
| `--referer-policy POL` | Limita o header `Referer` de saída (ex.: `no-referrer`, `strict-origin`) | Reduzir vazamento de URLs internas |
| `--timezone` / `--locale` / `--user-agent` | Alinha identidade HTTP ↔ JS (`Intl`, `Accept-Language`/`navigator.languages` BCP-47, `User-Agent`/`navigator.userAgent`) | Sessões com identidade consistente |
| `--isolated-eval` | Executa `evaluate` em *Isolated World* (ou por chamada via `evaluate({ isolated: true })`) | Imune a *prototype pollution* da página e sem poluir `window` |
| `--no-webdriver` | Define `navigator.webdriver = false` no modo MCP (equivalente a `Emulation.setAutomationOverride`, mantendo `serve --webdriver` na spec W3C) | Evitar falsos positivos simples em scripts de página |
| `--sandbox` / `--no-sandbox` | Ativa Seatbelt `deny-default` nos workers no macOS (auto sob `--strict-security`) | Isolar leitura de `$HOME`, escrita em disco e `exec` |
| `--no-spare` | Desativa o worker reserva aquecido (~31 MB RAM) | Pouca RAM ou vários agentes em paralelo |
| `--fast` | *Opt-in explícito*: pula imagens/fontes/mídia | Scraping puro de texto onde layout visual não importa |
| `--strict-security` | Bloqueia `localhost`, redes privadas, `file://` e ativa `--sandbox` no macOS | Ambientes multi-tenant ou páginas não confiáveis |

---

### 2. Exemplos de Ferramentas MCP na Prática

**Orientação completa em 1 chamada (`snapshot`) e economia de 92% na próxima (`delta`)**
```json
// 1ª chamada: retorna texto + elementos (e1, e2...) + iframes + alertas
{ "name": "snapshot", "arguments": {} }

// 2ª chamada após clicar/digitar: retorna apenas o que mudou (-91,9% bytes)
{ "name": "snapshot", "arguments": { "delta": true } }
```

**Preencher e enviar um formulário inteiro em 1 único RPC (`act`)**
```json
{
  "name": "act",
  "arguments": {
    "steps": [
      { "action": "fill", "selector": "#email", "value": "voce@exemplo.com" },
      { "action": "fill", "selector": "#password", "value": "minha-senha" },
      { "action": "click", "selector": "button[type=submit]" },
      { "action": "wait", "selector": ".dashboard" }
    ],
    "snapshot": true
  }
}
```

**Shadow DOM aberto e fechado (`>>>`) e Iframes Dinâmicos (`frame`)**
```json
// Atravessar Shadow DOM (aberto ou mode:"closed" / shadowrootmode="closed", inclusive aninhado)
// mantendo el.shadowRoot === null para o JS da página
{ "name": "fill", "arguments": { "selector": "x-card >>> input.search", "value": "rust" } }
{ "name": "click", "arguments": { "selector": "#outer >>> #inner >>> button.go" } }

// Interagir dentro de um iframe (índice listado em "Frames:" no snapshot)
{ "name": "fill", "arguments": { "frame": 1, "selector": "#code", "value": "123456" } }
{ "name": "press", "arguments": { "frame": 1, "key": "Enter" } }
```

---

### 3. Comandos Rápidos via Terminal (CLI)

| Objetivo | Comando |
| --- | --- |
| Baixar página em Markdown limpo | `agent-browser markdown https://example.com` |
| Baixar HTML após rodar o JavaScript | `agent-browser html https://example.com` |
| Tirar screenshot (PNG) | `agent-browser screenshot https://example.com -o page.png` |
| Salvar em PDF | `agent-browser pdf https://example.com -o page.pdf` |
| Executar JavaScript na página | `agent-browser eval https://example.com --script 'document.title'` |
| Extrair dados estruturados (JSON) | `agent-browser extract https://example.com --spec '{"titulo":"h1","links":"a"}'` |
| Usar com Playwright / Puppeteer | `agent-browser serve --cdp` *(conectar em `http://127.0.0.1:9222`)* |
| Usar com Selenium | `agent-browser serve --webdriver` |

---

## Garantia de Honestidade e Auditoria

Todo ganho reportado aqui pode ser auditado em minutos. Nenhuma regra de carregamento de mídia ou de espera de página (`settle`) foi alterada para "ganhar" benchmarks:

```sh
# 1. Confirmar ZERO linhas alteradas no carregamento/settle do motor (vs base upstream 5be02c6)
git diff --stat 5be02c6..HEAD -- \
  pkg/engine/web/page.blood \
  pkg/engine/web/page_settle.blood \
  pkg/engine/web/page_tasks.blood

# 2. Suíte oficial de fumaça (50/50)
node tests/smoke/smoke.mjs ./out/agent-browser --js

# 3. Suítes permanentes de recursos, estresse web real, confiabilidade e resiliência agêntica
python3 tests/agent/features_bench.py ./out/agent-browser                                # 11/11
python3 tests/agent/real_web_stress_bench.py ./out/agent-browser                         # 29/29 (13 arquétipos + 16 sites reais)
python3 tests/agent/reliability_bench.py ~/.local/bin/blood-browser ./out/agent-browser  # 13/13
python3 tests/agent/agentic_resilience_bench.py ./out/agent-browser                      # 14/14

# 4. Testes unitários dos pacotes modificados (1.299/1.299)
blood test pkg/netio pkg/css pkg/fonts pkg/paint pkg/engine/js pkg/app

# 5. Reproduzir o comparativo completo de 6 browsers
python3 tests/agent/competitor_benchmark.py --out bench/results/competitor_6browsers.json
```

### Documentação e Artefatos Adicionais no Repositório

- [`AGENT_BROWSER.md`](AGENT_BROWSER.md) — Registro técnico aprofundado de cada otimização por pacote (JS, CSS, Layout, Fonts, Raster, Paint, NetIO, MCP e macOS).
- [`bench/results/competitor_6browsers.json`](bench/results/competitor_6browsers.json) — Dados brutos completos do benchmark comparativo de 6 browsers.
- [`showcase/comparativo-metricas.html`](showcase/comparativo-metricas.html) — Comparativo visual interativo em HTML.
- [`docs/`](docs/) — Documentação de referência da base Blood Browser (CDP, WebDriver, HTTP API, CLI).

---

## Créditos e Licença

O **`v-browser`** é um fork otimizado e especializado para agentes de IA baseado no excelente projeto open-source [**blood-browser**](https://github.com/context-dot-dev/blood-browser) da [Context.dev](https://context.dev), escrito na linguagem [Blood](https://blood-lang.org).

Distribuído sob a mesma licença **MIT** — veja [`LICENSE`](LICENSE).
