# 🔍 FB Marketplace Analyzer — Scam Detection & Price Check for Facebook Marketplace

[![CI](https://github.com/its-me-prash/fb-marketplace-analyzer/actions/workflows/ci.yml/badge.svg)](https://github.com/its-me-prash/fb-marketplace-analyzer/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/its-me-prash/fb-marketplace-analyzer)](https://github.com/its-me-prash/fb-marketplace-analyzer/releases)
[![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-blue)](https://github.com/its-me-prash/fb-marketplace-analyzer)
[![MCP Server](https://img.shields.io/badge/MCP-server-8A2BE2)](#-use-it-from-your-ai-tool-mcp)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Analyze **Facebook Marketplace listings** straight from the command line or from your AI tool: a **0-100 scam score**, **market price comparison**, **vehicle deep analysis** (year, km, PS, TÜV) and **image extraction** — with **zero dependencies**, no API keys and no login.

Works as a **CLI**, a **Python library**, an **MCP server** (Claude, Cursor, Windsurf, VS Code, Codex CLI, Gemini CLI, …) and a **Claude skill/plugin**.

```
$ fb-analyze "https://www.facebook.com/marketplace/item/123456/"

╔════════════════════════════════════════════════════════════╗
║              FB MARKETPLACE ANALYZER                       ║
╚════════════════════════════════════════════════════════════╝

📋 LISTING
  Titel:    VW Golf 7 GTI 2.0 TSI Performance
  Preis:    22,900 EUR
  Standort: Berlin, Germany
  Bilder:   5

🚗 FAHRZEUG-DETAILS
  Baujahr: 2018
  Kilometer: 87,000 km
  Leistung: 245 PS
  Getriebe: Automatic
  TÜV bis: 04/2028

🛡️ SCAM SCORE: 82/100 — 🟢 Sieht gut aus
  Bildqualität........  20/20 ████████████████████  5 Bilder
  Beschreibung........  20/20 ████████████████████  Ausführlich
  Preisplausibilität..  15/15 ███████████████      Plausibel
  Kontakt & Zahlung...  15/15 ███████████████      Keine Warnsignale
  Zeitdruck...........   7/10 ███████░░░           "Muss weg"
  Verkäufer-Profil....  10/10 ██████████           Seit 2019
  Fahrzeug-Check......  10/10 ██████████           km plausibel

💰 MARKTPREISVERGLEICH
  Markt-Durchschnitt: 24,500 €
  Abweichung: -6.5%
  🟢 Marktgerecht
```

## Features

- **🛡️ Scam Score** — weighted 0-100 trust score across 7 factors (red flags: payment scams, pressure tactics, fake profiles)
- **💰 Market Price Comparison** — searches the web for comparable prices (autoscout24, mobile.de, idealo, kleinanzeigen, …)
- **🚗 Vehicle Deep Analysis** — year, km, PS/kW, TÜV, fuel, transmission, color
- **📸 Image Download** — all listing photos saved locally before the CDN links expire
- **🤖 MCP Server** — four tools for any MCP-capable AI assistant, incl. offline scoring of pasted listings
- **🧩 Claude Plugin & Skill** — one-command install in Claude Code, uploadable skill for claude.ai
- **🌍 Multi-language** — German + English listing support
- **📦 Zero Dependencies** — pure Python 3.8+ stdlib, runs on Windows/macOS/Linux

## Table of Contents

- [Installation](#installation)
- [CLI Usage](#cli-usage)
- [Use it from your AI tool (MCP)](#-use-it-from-your-ai-tool-mcp)
- [Claude plugin & skill](#-claude-plugin--skill)
- [Scam Score](#scam-score)
- [How it works](#how-it-works)
- [Use as a library](#use-as-a-library)
- [FAQ](#faq)
- [Limitations](#limitations)

## Installation

```bash
pip install git+https://github.com/its-me-prash/fb-marketplace-analyzer.git
```

With the MCP server (needs Python 3.10+):

```bash
pip install "fb-marketplace-analyzer[mcp] @ git+https://github.com/its-me-prash/fb-marketplace-analyzer.git"
```

Or just clone it — the core has **no dependencies at all**:

```bash
git clone https://github.com/its-me-prash/fb-marketplace-analyzer.git
cd fb-marketplace-analyzer
python -m fb_analyzer "https://www.facebook.com/marketplace/item/123456/"
```

## CLI Usage

```bash
fb-analyze "https://www.facebook.com/marketplace/item/123456/"

# Save report as JSON
fb-analyze URL --output report.json

# JSON-only output (for piping)
fb-analyze URL --json

# Custom image directory / skip images / skip price check
fb-analyze URL --image-dir ./car_photos
fb-analyze URL --no-images --no-price-check

# Save raw HTML for debugging
fb-analyze URL --raw-html
```

Supported URL formats:

```
https://www.facebook.com/marketplace/item/123456789/
https://www.facebook.com/share/ABC123/?mibextid=wwXIfr
https://m.facebook.com/marketplace/item/123456789/
```

## 🤖 Use it from your AI tool (MCP)

The built-in **MCP server** (`fb-marketplace-mcp`, stdio transport) exposes four tools to any [Model Context Protocol](https://modelcontextprotocol.io) client:

| Tool | What it does |
|---|---|
| `fb_analyze_listing` | Full pipeline: scrape + scam score + price check for a listing URL |
| `fb_scrape_listing` | Raw listing data only (title, price, seller, images) |
| `fb_score_listing` | Score a listing from **pasted text** — works offline, no URL needed |
| `fb_compare_prices` | Standalone market price check for any item |

Install first: `pip install "fb-marketplace-analyzer[mcp] @ git+https://github.com/its-me-prash/fb-marketplace-analyzer.git"`

### Claude Code

```bash
claude mcp add fb-marketplace -- fb-marketplace-mcp
```

### Claude Desktop

`claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "fb-marketplace": {
      "command": "fb-marketplace-mcp"
    }
  }
}
```

### Cursor / Windsurf / Cline / Continue / Zed

Same pattern — add to the client's MCP config (e.g. Cursor `~/.cursor/mcp.json`):

```json
{
  "mcpServers": {
    "fb-marketplace": {
      "command": "fb-marketplace-mcp"
    }
  }
}
```

### VS Code (GitHub Copilot)

`.vscode/mcp.json`:

```json
{
  "servers": {
    "fb-marketplace": {
      "type": "stdio",
      "command": "fb-marketplace-mcp"
    }
  }
}
```

### OpenAI Codex CLI

`~/.codex/config.toml`:

```toml
[mcp_servers.fb-marketplace]
command = "fb-marketplace-mcp"
```

### Gemini CLI

`~/.gemini/settings.json`:

```json
{
  "mcpServers": {
    "fb-marketplace": {
      "command": "fb-marketplace-mcp"
    }
  }
}
```

> If `fb-marketplace-mcp` is not on the client's PATH, use
> `python -m fb_analyzer.mcp_server` as the command instead (with
> `"args": ["-m", "fb_analyzer.mcp_server"]` and the repo in `PYTHONPATH`).

Then just paste a Marketplace link into your assistant: *"Is this a scam? https://www.facebook.com/marketplace/item/…"*

## 🧩 Claude plugin & skill

**Claude Code** — the repo is its own plugin marketplace:

```
/plugin marketplace add its-me-prash/fb-marketplace-analyzer
/plugin install fb-marketplace-analyzer@fb-marketplace-analyzer
```

That installs the **skill** (auto-triggers on Marketplace links) and wires up the **MCP server**.

**claude.ai** — build the self-contained skill zip and upload it under Settings → Capabilities → Skills:

```bash
python scripts/package_skill.py   # → dist/fb-marketplace-analyzer-skill.zip
```

## Scam Score

The scam score is calculated from 7 weighted factors:

| Factor | Max Points | What it checks |
|--------|-----------|----------------|
| Image Quality | 20 | Number of photos (0-5+) |
| Description | 20 | Length and detail level |
| Price Plausibility | 15 | Realistic price for category |
| Contact & Payment | 15 | Suspicious payment methods, external messaging |
| Urgency/Pressure | 10 | "Must sell today", "ASAP", etc. |
| Seller Profile | 10 | Account age, name present |
| Category Check | 10 | Vehicle: km plausibility, TÜV |

**Interpretation:**
- 90-100: ✅ Very trustworthy
- 70-89: 🟢 Looks good
- 50-69: 🟡 Some concerns
- 30-49: 🟠 Suspicious
- 0-29: 🔴 Likely scam

## Market price methodology

Scraped price samples are small, right-skewed and full of unrelated hits, so a
plain average is not usable — a single mistyped listing can move it by 60%.
The comparison therefore works like this:

1. **Log space.** Prices are roughly lognormal with a heavy upper tail, so all
   filtering happens on `ln(price)`, which removes most of the skew.
2. **Outlier removal via modified z-score.** `M = 0.6745 * (x - median) / MAD`,
   flagged above `3.5` (Iglewicz & Hoaglin). Preferred over the common
   `1.5 × IQR` fence, which flags a perfectly normal point in roughly a
   quarter of samples at n=20. Skipped below n=8, and when MAD collapses to
   zero because most asking prices are identical round numbers.
3. **Median, never the mean.** The geometric mean is reported alongside as a
   cross-check — if the two diverge materially, the sample is flagged rather
   than trusted.
4. **Sample-size gates.** `reliable` at n≥5, `provisional` at n=3–4, and below
   three comparables **no price verdict is issued at all** — only the range.
5. **Vehicle normalization.** Comparables are adjusted to the subject's
   mileage and age using published hedonic coefficients for the European
   market (≈ −7.3% per year, ≈ −0.28% per 1,000 km), from Kihm & Vance (2014,
   ADAC data, N=371,082, R²=0.94) and Ziacik (2023, EU listings, N=474,124).
   The adjustment refuses to extrapolate beyond those studies' data range.

Every report states how many prices were used, which were discarded as
outliers, and how much weight the result deserves.

## Deep extraction

Listing pages are rendered from Relay and ship their query results as JSON
inside `<script type="application/json">` blocks. That payload carries far
more than the link-preview tags: creation time (so: how long has this been
sitting?), sold/pending state, structured condition, coordinates and postal
code, delivery options, the complete photo set, and for vehicles the make,
model, odometer, transmission, fuel and seller type as discrete fields.

Structured fields beat text parsing, and not by a little. Given a description
reading *"Bei 87.000 km Service gemacht. Schaltung top."* on a car whose
seller selected 145,000 km and automatic, the text parser reports 87,000 km
and manual — both wrong. The structured record gets both right.

Deep extraction runs by default and **degrades quietly**: when the payload
holds no listing object, the Open Graph result is returned unchanged, so this
path can only ever add information.

> **A note on how this works.** Facebook serves the full server-rendered
> payload to clients it classifies as search-engine crawlers, and the thin
> variant (or an outright refusal) to everything else — so the deep path
> presents a crawler user agent. Facebook's `robots.txt` allows named search
> crawlers and disallows everything else, and automated access is against
> Facebook's terms regardless. Decide for yourself whether that trade is one
> you want. To stay on the plain Open Graph path:
>
> ```python
> scrape(url, deep=False)                    # per call
> fb_analyzer.scraper.DEEP_FETCH = False     # globally
> ```

## How it works

Facebook serves **Open Graph meta tags** in every public listing page for social sharing previews. This tool extracts:

```html
<meta property="og:title" content="VW Golf GTI..." />
<meta property="og:description" content="245 PS, 87.000 km..." />
<meta property="og:image" content="https://scontent.fbcdn.net/..." />
<meta property="product:price:amount" content="22900" />
<meta property="product:price:currency" content="EUR" />
```

Additionally, it parses embedded JSON data structures and JSON-LD for seller info, location, and additional images.

**No login, no cookies, no API keys.**

## Use as a library

```python
from fb_analyzer import scrape, analyze, calculate_scam_score, compare_prices

result = scrape("https://www.facebook.com/marketplace/item/123456/")
listing = result["listing"]

analysis = analyze(listing)
print(f"Category: {analysis['category']}")

scam = calculate_scam_score(listing, analysis)
print(f"Trust: {scam['score']}/100 — {scam['rating']}")

prices = compare_prices(analysis)
print(f"Market avg: {prices.get('market_avg')} €")
```

All stages take plain dicts — you can skip `scrape()` and score manually
collected listing data (that's exactly what the `fb_score_listing` MCP tool
does).

## FAQ

**Does this need a Facebook account, login or API key?**
No. It only reads the Open Graph tags and embedded JSON that Facebook serves publicly for link previews.

**Can it detect every scam?**
No tool can. The score flags statistical risk signals (payment methods, pressure tactics, implausible prices, thin profiles). Treat it as a second opinion, not a verdict — and never pay in advance.

**Why does scraping sometimes fail with HTTP 403?**
Facebook rate-limits repeated requests per IP. Wait a bit, try another network, or paste the listing text and let the `fb_score_listing` MCP tool score it offline.

**Does it work outside Germany?**
Yes. Parsing is German + English; price comparison currently targets German-speaking market sources (autoscout24, mobile.de, idealo, …), so price verdicts are most meaningful for DE/AT/CH listings.

**Which AI tools can use this?**
Anything that speaks MCP: Claude Code, Claude Desktop, Cursor, Windsurf, VS Code (Copilot), Cline, Continue, Zed, OpenAI Codex CLI, Gemini CLI and more — see [the MCP section](#-use-it-from-your-ai-tool-mcp).

**Is this legal?**
It reads only publicly served preview metadata of listings you look at anyway, downloads nothing behind a login, and sends no automated bulk traffic. Use it for your own purchase decisions and respect Facebook's terms and local law.

## Limitations

- Only **public** listings work (login-required content won't load)
- Facebook image CDN URLs can **expire** within hours — download promptly
- Some listings may require JavaScript rendering (OG tags still available)
- Price comparison relies on web search results
- Facebook may rate-limit or block repeated requests from the same IP

## Project Structure

```
fb-marketplace-analyzer/
├── fb_analyzer/
│   ├── cli.py               # CLI interface + report formatting
│   ├── scraper.py           # HTTP scraper + HTML parsing
│   ├── analyzer.py          # Category detection + vehicle details
│   ├── scam_scorer.py       # 7-factor scam score calculator
│   ├── price_comparator.py  # Web-based market price search
│   └── mcp_server.py        # MCP server (4 tools)
├── skills/fb-marketplace-analyzer/   # Agent skill
├── .claude-plugin/          # Claude Code plugin + marketplace manifest
├── scripts/package_skill.py # Builds the claude.ai skill zip
├── tests/
├── AGENTS.md                # Map + rules for AI coding agents
├── llms.txt                 # Machine-readable project summary
└── pyproject.toml
```

## License

[MIT](LICENSE)
