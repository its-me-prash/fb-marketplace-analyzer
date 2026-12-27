# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [2.2.1] — 2026-12-28

### Security
- **HTTPS requests now verify certificates.** The scraper and the price
  comparison had verification switched off, so someone on the same network
  could read or alter the traffic. If requests now fail with
  `CERTIFICATE_VERIFY_FAILED` on a python.org build for macOS, run
  `Install Certificates.command` from the Python folder once.

### Fixed
- **A login wall is no longer scored as a listing.** When Facebook answered
  with its login page, `scrape()` returned `success: true` with an empty
  listing, and that got a trust score (44 in a live check). It now returns
  `success: false` with a clear error. Pages without any listing data are
  handled the same way.

## [2.2.0] — 2026-08-05

### Added
- **Deep extraction from the embedded JSON payload.** Listing pages ship their
  Relay query results as JSON; that record holds far more than the link-preview
  tags. Newly available: listing age (`creation_time`), sold/pending state,
  structured condition, coordinates and postal code, delivery options, the
  complete photo set, and for vehicles the make, model, odometer, transmission,
  fuel and seller type as discrete fields.
- Structured vehicle fields now override the text parser. On a listing whose
  description says *"Bei 87.000 km Service gemacht. Schaltung top."* while the
  seller selected 145,000 km and automatic, the text parser got both wrong; the
  structured record gets both right.
- Sold and pending listings are called out in the CLI and MCP reports, along
  with how long a listing has been online.

### Changed
- **A scam-score factor that cannot be checked no longer scores a neutral
  5/10.** Facebook withholds seller identity, join date and ratings from
  anonymous requests, so "Verkäufer-Profil" was quietly awarding half marks to
  every listing alike — presenting a guess as a measurement. It is now marked
  not assessable, drops out of the normalization (max falls 100 → 90), and the
  report says so explicitly.

### Notes
- Deep extraction degrades quietly: with no listing object in the payload the
  Open Graph result is returned unchanged, so it can only add information.
- The deep path presents a search-crawler user agent, because that is what
  Facebook serves the full server-rendered payload to. Disable it with
  `scrape(url, deep=False)` or `scraper.DEEP_FETCH = False`; see the README for
  the robots.txt and terms-of-service caveat.

## [2.1.0] — 2026-08-05

### Changed
- **Market prices are no longer averaged.** The old arithmetic mean over
  scraped prices was dominated by typos and unrelated hits — on a test sample
  it landed 64% off. Prices are now filtered for outliers in log space via the
  modified z-score (median/MAD, threshold 3.5) and reported as a median, with
  the geometric mean as a cross-check. Below three comparables no price
  verdict is issued at all; results carry a `reliable`/`provisional` rating
  and disclose which prices were discarded.
- Vehicle comparables are normalized to the subject's mileage and age using
  published European hedonic coefficients (≈ −7.3%/year, ≈ −0.28%/1,000 km),
  refusing to extrapolate beyond the source studies' data range.

### Security
- **URL allowlist for the MCP server.** It previously fetched any URL handed
  to it, so a prompt could point it at cloud metadata endpoints or internal
  services. Only Facebook Marketplace listing and share URLs are accepted now;
  credential-disguised hosts, explicit ports and non-HTTPS schemes are refused.
- **Untrusted-content handling.** Listing text is written by strangers and fed
  to a language model. Instruction-shaped markup is now defanged, field length
  is capped, results carry an explicit `content_warning`, and error messages
  that echo scraped text are sanitized too.

### Upgrade notes
- `price_comparison["market_avg"]` still exists but now carries the **median**,
  not the arithmetic mean. Code that relied on the old averaging behaviour will
  get different (better) numbers.
- When fewer than three comparable prices are found, the `market_*` keys are
  now absent and no verdict is issued. Guard on
  `price_comparison["confidence"] != "insufficient"` before reading them.
- The MCP server now rejects URLs outside the Facebook Marketplace allowlist.
  Callers that passed arbitrary URLs will receive `success: false`.

## [2.0.0] — 2026-08-04

The AI-tools release: the analyzer now plugs into basically everything.

### Added
- **MCP server** (`fb-marketplace-mcp` / `python -m fb_analyzer.mcp_server`)
  with four tools: `fb_analyze_listing` (full pipeline),
  `fb_scrape_listing` (raw data), `fb_score_listing` (offline scoring of
  pasted listings) and `fb_compare_prices` (standalone market price check).
  Works with Claude Code, Claude Desktop, Cursor, Windsurf, VS Code, Zed,
  Codex CLI, Gemini CLI and any other MCP client. Compatible with MCP
  Python SDK 1.x and 2.x. Install via the new `[mcp]` extra.
- **Claude Code plugin**: the repo is now installable directly —
  `/plugin marketplace add its-me-prash/fb-marketplace-analyzer` — bundling
  the skill and the MCP server (`.claude-plugin/`, `.mcp.json`).
- **Portable agent skill** under `skills/fb-marketplace-analyzer/` plus
  `scripts/package_skill.py`, which builds a self-contained zip for
  claude.ai skill uploads.
- `AGENTS.md` (architecture map + rules for coding agents), `llms.txt`,
  this changelog, and a CI workflow running the test suite on
  Python 3.8–3.14.
- MCP server smoke tests (`tests/test_mcp_server.py`, auto-skip when `mcp`
  is not installed).

### Changed
- Modern packaging: `pyproject.toml` replaces `setup.py`; new console script
  `fb-marketplace-mcp` next to `fb-analyze`.
- All output paths are now portable (system temp dir instead of hardcoded
  `/tmp`) — the tool now works on Windows out of the box.
- CLI output no longer crashes on legacy Windows console codepages.
- `scrape()` gained `download_images=`/`save_html=` switches and returns
  `raw_html_path`; `--no-images` now actually skips the download instead of
  downloading to a default directory.

### Removed
- Duplicated package copy under `claude-skill/` — the skill now uses the
  main `fb_analyzer` package directly.

## [1.0.0] — 2026-08-02

### Added
- Initial release: zero-dependency Facebook Marketplace listing analyzer.
- Scraper for public listings (Open Graph tags, JSON-LD, embedded JSON,
  CDN image URLs) with image download.
- Category detection (vehicle, electronics, furniture, real estate,
  general) and vehicle detail extraction (year, mileage, PS/kW, fuel,
  transmission, TÜV, color).
- 7-factor scam/trust score (0-100) with red-flag detection for payment
  scams, pressure tactics and thin seller profiles.
- Market price comparison via web search (autoscout24, mobile.de, idealo,
  kleinanzeigen, ...) with verdict.
- CLI (`fb-analyze`, `python -m fb_analyzer`) with JSON export, plus a
  Claude skill.

[2.2.1]: https://github.com/its-me-prash/fb-marketplace-analyzer/releases/tag/v2.2.1
[2.2.0]: https://github.com/its-me-prash/fb-marketplace-analyzer/releases/tag/v2.2.0
[2.1.0]: https://github.com/its-me-prash/fb-marketplace-analyzer/releases/tag/v2.1.0
[2.0.0]: https://github.com/its-me-prash/fb-marketplace-analyzer/releases/tag/v2.0.0
[1.0.0]: https://github.com/its-me-prash/fb-marketplace-analyzer/releases/tag/v1.0.0
