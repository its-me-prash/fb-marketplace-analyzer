# AGENTS.md

Guidance for AI coding agents working in this repository.

## What this project is

`fb-marketplace-analyzer` analyzes public Facebook Marketplace listings:
scraping (OG tags + embedded JSON), category detection, vehicle detail
extraction, a 7-factor 0-100 scam/trust score, and web-based market price
comparison. It ships as a zero-dependency CLI, a Python library, an MCP
server for AI tools, and a Claude skill/plugin.

## Hard rules

- **The core package (`fb_analyzer/`) must stay pure Python 3.8+ stdlib.**
  No third-party imports outside `fb_analyzer/mcp_server.py`. The only
  optional dependency is `mcp` (extra: `fb-marketplace-analyzer[mcp]`),
  guarded by try/except in `mcp_server.py`.
- `mcp_server.py` must keep working with both MCP SDK 1.x
  (`mcp.server.fastmcp.FastMCP`) and 2.x (`mcp.server.MCPServer`).
- No hardcoded POSIX paths (`/tmp/...`) — use
  `fb_analyzer.scraper.default_image_dir()` / `tempfile.gettempdir()`.
  The code must run on Windows, macOS and Linux.
- Console output must survive legacy Windows codepages: keep the
  `sys.stdout.reconfigure(encoding="utf-8", errors="replace")` guards.

## Architecture map

| File | Responsibility |
|---|---|
| `fb_analyzer/scraper.py` | HTTP fetch, OG/JSON-LD/embedded-JSON parsing, image download |
| `fb_analyzer/analyzer.py` | Category detection, vehicle details, price parsing |
| `fb_analyzer/scam_scorer.py` | 7-factor 0-100 trust score + markdown report |
| `fb_analyzer/price_comparator.py` | Web search for market prices + verdict |
| `fb_analyzer/market_stats.py` | Robust price statistics + vehicle normalization |
| `fb_analyzer/sanitize.py` | URL allowlist (SSRF) + untrusted-text handling |
| `fb_analyzer/deep_parser.py` | Structured extraction from the embedded JSON payload |
| `fb_analyzer/cli.py` | Terminal UI (`fb-analyze`, `python -m fb_analyzer`) |
| `fb_analyzer/mcp_server.py` | MCP server (`fb-marketplace-mcp`), 4 tools |
| `skills/fb-marketplace-analyzer/SKILL.md` | Agent skill (Claude Code plugin + claude.ai upload) |
| `.claude-plugin/` + `.mcp.json` | Claude Code plugin + marketplace manifest |
| `scripts/package_skill.py` | Builds the self-contained skill zip |

Data flow: `scrape(url)` → `listing` dict → `analyze(listing)` → `analysis`
dict → `calculate_scam_score(listing, analysis)` + `compare_prices(analysis)`.
All stages accept plain dicts, so scoring also works on manually pasted
listing data (no scrape) — the MCP tool `fb_score_listing` relies on that.

## Build & test

```bash
python tests/test_analyzer.py        # core suite, stdlib only
python tests/test_mcp_server.py      # MCP layer (auto-skips if mcp missing)
pip install -e ".[mcp]"              # dev install incl. MCP server
python scripts/package_skill.py      # build claude.ai skill zip → dist/
```

Tests are plain scripts (no pytest). Exit code 0 = pass. Add new checks in
the same style: print ✅/❌ per case, return `(passed, total)`.

## Conventions

- Version lives in `fb_analyzer/__init__.py` (`__version__`) and
  `pyproject.toml` — bump both, plus `.claude-plugin/plugin.json` and
  `marketplace.json`, and add a `CHANGELOG.md` entry.
- Scoring notes/verdicts are intentionally German (target audience);
  code, docstrings and README are English.
- MCP tools return dicts including a ready-to-render `report_markdown`
  field; errors return `{"success": false, "error", "hint"}` — never raise
  through the MCP boundary.
- **Every URL the server fetches must pass `validate_listing_url()`**, and
  every seller-authored string handed to a model must pass through
  `sanitize_listing()` / `sanitize_untrusted_text()`. Listing text is written
  by strangers; error messages that echo it are sanitized too.
- Never report a market price from a mean, and never from fewer than three
  comparables. Use `market_stats()` — it encodes both rules.
- **Deep extraction must never be able to lose a listing.** `extract_deep_fields()`
  returns `None` when the payload has no listing object, `merge_into_listing()`
  only ever adds, and `scrape()` wraps the deep path in a try/except plus a
  plain-user-agent retry. Facebook changes payload shapes without notice; a
  parse failure has to cost fields, never the whole result.
- Locate objects in the payload by **shape** (predicate walk), never by a fixed
  index path — nesting depth varies between renders.
- A scam-score factor that cannot be checked gets `max: 0` and drops out of the
  normalization. Never score an unknowable factor with a neutral middle value;
  that reads as information where there is none.
- Keep tool schemas flat (no nested params objects) for maximum MCP client
  compatibility.
