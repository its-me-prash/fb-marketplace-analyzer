# 🔍 Facebook Marketplace Analyzer

Analyze Facebook Marketplace listings from the command line — **zero dependencies**, no API keys, no login required.

```
$ python -m fb_analyzer "https://www.facebook.com/marketplace/item/123456/"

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

- **🛡️ Scam Score** — Weighted 0-100 trust score across 7 factors
- **💰 Market Price Comparison** — Searches Google for comparable prices
- **🚗 Vehicle Deep Analysis** — Year, km, PS, TÜV, fuel, transmission, color
- **📸 Image Download** — All listing photos saved locally
- **⚠️ Red Flag Detection** — Payment scams, pressure tactics, fake profiles
- **🌍 Multi-language** — German + English listing support
- **📦 Zero Dependencies** — Pure Python 3.8+ stdlib

## Installation

```bash
git clone https://github.com/YOUR_USERNAME/fb-marketplace-analyzer.git
cd fb-marketplace-analyzer

# That's it! No pip install needed.
```

Or install as a CLI tool:

```bash
pip install -e .
fb-analyze "https://www.facebook.com/marketplace/item/123456/"
```

## Usage

### Basic

```bash
python -m fb_analyzer "https://www.facebook.com/marketplace/item/123456/"
```

### With options

```bash
# Save report as JSON
python -m fb_analyzer URL --output report.json

# JSON-only output (for piping)
python -m fb_analyzer URL --json

# Custom image directory
python -m fb_analyzer URL --image-dir ./car_photos

# Skip image download
python -m fb_analyzer URL --no-images

# Skip price comparison (faster)
python -m fb_analyzer URL --no-price-check

# Save raw HTML for debugging
python -m fb_analyzer URL --raw-html
```

### Supported URL formats

```
https://www.facebook.com/marketplace/item/123456789/
https://www.facebook.com/share/ABC123/?mibextid=wwXIfr
https://m.facebook.com/marketplace/item/123456789/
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

## Project Structure

```
fb-marketplace-analyzer/
├── fb_analyzer/
│   ├── __init__.py
│   ├── __main__.py          # python -m entry point
│   ├── cli.py               # CLI interface + report formatting
│   ├── scraper.py           # HTTP scraper + HTML parsing
│   ├── analyzer.py          # Category detection + vehicle details
│   ├── scam_scorer.py       # 7-factor scam score calculator
│   └── price_comparator.py  # Google-based market price search
├── tests/
│   └── test_analyzer.py
├── README.md
├── LICENSE                  # MIT
├── setup.py
├── requirements.txt         # empty (zero deps!)
└── .gitignore
```

## Use as a library

```python
from fb_analyzer.scraper import scrape
from fb_analyzer.analyzer import analyze
from fb_analyzer.scam_scorer import calculate_scam_score
from fb_analyzer.price_comparator import compare_prices

# Scrape
result = scrape("https://www.facebook.com/marketplace/item/123456/")
listing = result["listing"]

# Analyze
analysis = analyze(listing)
print(f"Category: {analysis['category']}")
print(f"Price: {analysis['price']} {analysis['currency']}")

# Scam score
scam = calculate_scam_score(listing, analysis)
print(f"Trust: {scam['score']}/100 — {scam['rating']}")

# Price comparison
prices = compare_prices(analysis)
print(f"Market avg: {prices.get('market_avg')} €")
```

## Limitations

- Only **public** listings work (login-required content won't load)
- Facebook image CDN URLs can **expire** within hours — download promptly
- Some listings may require JavaScript rendering (OG tags still available)
- Price comparison relies on Google search results
- Facebook may rate-limit or block repeated requests from the same IP

## License

MIT
