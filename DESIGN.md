# DESIGN.md: v-browser

Visual contract for **v-browser** based on **Google Luminous Design** (`dark-luminous`), sharing visual cohesion with [QuipVoice](https://github.com/Emansecio/QuipVoice).

## Brand Identity

- **Product:** `v-browser`
- **Adjectives:** fast, surgical, lightweight, honest
- **Luminous Spectrum:** `Gemini Core` (`#3B82F6` → `#6366F1` → `#8B5CF6`)
- **Signature Mark:** Dark obsidian macOS-style squircle (`#0B0D14`) framed by a thin electric blue-to-violet luminous rim (`1.5 px`) enclosing a faceted white-to-violet geometric `V`.

## Tokens

```yaml
theme: dark-luminous
colors:
  bg_canvas: "#050507"
  bg_surface_1: "#0D1017"
  bg_surface_2: "#16181D"
  bg_surface_3: "#1F2229"
  border_subtle: "rgba(255, 255, 255, 0.08)"
  border_hover: "rgba(255, 255, 255, 0.16)"
  text_display: "#F8F9FA"
  text_primary: "#E8EAED"
  text_secondary: "#9AA0A6"
  text_muted: "#8E959E"
  accent_blue: "#3B82F6"
  accent_indigo: "#6366F1"
  accent_violet: "#8B5CF6"
  cta_gradient_start: "#2563EB"
  cta_gradient_end: "#7C3AED"
typography:
  font_sans: "SF Pro Text / Inter"
  font_mono: "SF Mono / JetBrains Mono"
  casing: "sentence-case"
geometry:
  card_radius: "14px"
  control_radius: "10px"
  pill_radius: "9999px"
```

## Visual Assets (`docs/images/`)

All documentation graphics are exported as tight-cropped `RGBA` PNGs with transparent outer corners so they composite seamlessly on both GitHub Light and GitHub Dark themes:

- `docs/images/logo.png` (`256×256`, displayed at `88×88`): Centered repository mark above `<h1>`.
- `docs/images/command-pill.png` (`480×124`, displayed at `210px`): Luminous floating CLI pill (`$ v-browser mcp`).
- `docs/images/architecture-flow.png` (`1278×250`, displayed at `760px`): 5-stage horizontal pipeline (`AI Agent → Snapshot & Act → Native Engine → Real Web DOM → Clean Output`).
- `docs/images/performance-metrics.png` (`1248×382`, displayed at `680px`): 3-card hero metrics strip (`3.3–5.1×`, `27 MB`, `12 / 12`).
- `docs/images/card-mcp.png` & `docs/images/card-security.png` (`786×638` each, displayed side-by-side at `46%`): Symmetrical capability showcase cards.

## Repository Presentation Rules

- Bilingual parity: `README.md` (English) and `README.pt-BR.md` (Português BR) with a centered language toggle directly beneath the subtitle.
- Zero `shields.io` badge strips, zero emojis, zero ALL-CAPS eyebrows, zero fake benchmark figures.
- Every metric printed in visuals or tables must map directly to checked-in benchmark artifacts (`bench/results/competitor_6browsers.json`) or reproducible local test commands.
