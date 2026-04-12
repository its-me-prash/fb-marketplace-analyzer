---
name: fb-marketplace-analyzer
description: >
  Analyze Facebook Marketplace listings with scam detection, price comparison, and image analysis.
  ALWAYS use this skill when the user shares any Facebook Marketplace link, any URL containing
  "facebook.com/marketplace", "facebook.com/share", "fb.com", or "marketplace/item". Also trigger
  when the user asks to: "check this listing", "analyze this offer", "is this a scam", "what do
  you think of this car/item on Facebook", "FB Marketplace", "Marketplace Angebot prüfen",
  "ist das ein guter Deal", "Scam check", or any variation. The skill extracts listing data,
  calculates a 0-100 Scam Score, compares market prices, downloads images for visual analysis,
  and generates a full purchase recommendation. Works WITHOUT API keys or login — pure Python
  stdlib. Supports vehicles (cars, motorcycles), electronics, furniture, real estate, and all
  other categories. Handles share links, direct item links, and mobile links.
---

# Facebook Marketplace Analyzer — Claude Skill

## When to Use

Trigger this skill when ANY of these are true:
- User posts a URL containing `facebook.com/marketplace`, `facebook.com/share`, or `fb.com`
- User says: "check this listing", "analyze", "scam?", "good deal?", "was denkst du?"
- User asks about a Facebook Marketplace listing in any language
- User pastes a link and wants a purchase opinion

## How It Works

This skill bundles a complete Python analyzer in `fb_analyzer/`. Claude copies it to the
working directory, runs it, then enriches the output with Claude Vision image analysis.

**No API keys, no login, no pip installs.** Pure Python 3.8+ stdlib.

## Step-by-Step Workflow

### Step 1: Copy the analyzer to working directory

```bash
cp -r /mnt/skills/user/fb-marketplace-analyzer/fb_analyzer /home/claude/fb_analyzer
```

### Step 2: Run the scraper + full analysis pipeline

```bash
cd /home/claude
python3 -c "
import json, sys
sys.path.insert(0, '.')
from fb_analyzer.scraper import scrape
from fb_analyzer.analyzer import analyze
from fb_analyzer.scam_scorer import calculate_scam_score
from fb_analyzer.price_comparator import compare_prices

# Scrape listing
result = scrape('USER_URL_HERE', output_dir='/home/claude/fb_images')

if not result.get('success'):
    print(json.dumps({'success': False, 'error': result.get('error')}))
    sys.exit(1)

listing = result['listing']

# Analyze
analysis = analyze(listing)

# Scam score
scam = calculate_scam_score(listing, analysis)

# Price comparison (searches Google)
prices = compare_prices(analysis)

# Output everything
output = {
    'success': True,
    'listing': listing,
    'analysis': analysis,
    'scam_score': scam,
    'price_comparison': prices,
}
print(json.dumps(output, indent=2, ensure_ascii=False, default=str))
" 2>/tmp/fb_stderr.log
```

Replace `USER_URL_HERE` with the actual URL from the user's message.

**If the scraper fails** (HTTP 403, timeout, etc.):
- Tell the user Facebook may be blocking — suggest trying a VPN
- Check `/tmp/fb_stderr.log` for error details
- If raw HTML was saved (`/tmp/fb_raw.html`), examine it for clues

### Step 3: Parse the JSON output

Read the JSON output from stdout. Key fields:

```
output.listing.title         → Listing title
output.listing.price         → Price (string)
output.listing.currency      → Currency code
output.listing.description   → Full description
output.listing.location      → Location
output.listing.seller         → Seller name
output.listing.image_count   → Number of images found
output.listing.downloaded_images → List of local file paths

output.analysis.category     → "vehicle" | "electronics" | "furniture" | ...
output.analysis.price        → Parsed numeric price (float)
output.analysis.vehicle_details → {year, mileage_km, horsepower, fuel_type, ...}

output.scam_score.score      → 0-100 trust score
output.scam_score.rating     → Human-readable rating with emoji
output.scam_score.factors    → Array of scored factors

output.price_comparison.market_avg    → Average market price
output.price_comparison.diff_percent  → % difference from listing price
output.price_comparison.verdict       → Price assessment with emoji
```

### Step 4: View and analyze images with Claude Vision

List downloaded images:

```bash
ls -la /home/claude/fb_images/
```

Then use the `view` tool on each image file. For each image, analyze:

**For vehicles:**
- Exterior: paint condition, dents, rust, scratches, panel gaps (accident indicator)
- Interior: seat wear, dashboard condition, steering wheel, headliner
- Tires: tread depth, brand if visible, sidewall condition
- Dashboard: mileage reading — compare with claimed km for plausibility
- Engine bay: cleanliness, fluid levels, modifications
- Undercarriage: rust, damage, frame integrity
- Color consistency: mismatched panels = possible accident repair

**For all items:**
- Are these real photos or stock/stolen images? (watermarks, studio lighting)
- Actual condition vs. described condition
- Brand/model authenticity
- Missing parts or hidden damage
- Background/environment clues

### Step 5: Present the full report to the user

Use this format (adapt language to user's language):

---

## 📋 Listing-Übersicht

| | |
|---|---|
| **Titel** | {title} |
| **Preis** | {price} {currency} |
| **Standort** | {location} |
| **Verkäufer** | {seller} |
| **Kategorie** | {category} |
| **Bilder** | {image_count} |

## 🚗 Fahrzeug-Details *(only if category = vehicle)*

| | |
|---|---|
| **Baujahr** | {year} |
| **Kilometer** | {mileage_km} km |
| **Leistung** | {horsepower} PS |
| **Kraftstoff** | {fuel_type} |
| **Getriebe** | {transmission} |
| **TÜV bis** | {tuev_until} |
| **Farbe** | {color} |

## 🛡️ Scam Score: {score}/100 — {rating}

Show each factor with its score, max, and a visual bar.
Explain what drove the score up or down.

## 💰 Marktpreisvergleich

Show market_avg, market range, diff_percent, and verdict.
If price is below market, note whether it's a deal or a scam signal.

## 📸 Bildanalyse

For each image viewed with Claude Vision, provide specific observations.
Note anything suspicious or concerning.

## ⚠️ Red Flags

List any concerns found across all analysis steps.

## ✅ Positive Indikatoren

List good signs (detailed description, many photos, established seller, etc.)

## 📝 Empfehlung

Clear buy / negotiate / avoid recommendation with reasoning.

## 💡 Fragen an den Verkäufer

3-6 specific questions based on gaps in the listing.

---

## Important Notes

- The scraper works by extracting OG meta tags that Facebook serves for social sharing
- Only PUBLIC listings can be scraped — login-required content won't work
- Facebook CDN image URLs expire within hours — images are downloaded immediately
- If scraping fails, ask the user to paste the listing text + screenshots manually
- The price comparator searches Google — results depend on search availability
- Always present the scam score WITH the factor breakdown, not just the number
- Speak the user's language (German if they write German, English if English)
