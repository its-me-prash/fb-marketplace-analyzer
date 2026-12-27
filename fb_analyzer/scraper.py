"""
Facebook Marketplace Scraper — direct HTTP, no API keys, no login.

Extracts Open Graph tags, JSON-LD, embedded data, and CDN image URLs
from public Facebook Marketplace listings.
"""

import re
import json
import html
import time
import ssl
import gzip
import io
import os
import tempfile
import urllib.parse
import urllib.request
import urllib.error
from http.cookiejar import CookieJar

from fb_analyzer.deep_parser import extract_deep_fields, merge_into_listing


def default_image_dir():
    """Writable default directory for downloaded listing images (portable)."""
    return os.path.join(tempfile.gettempdir(), "fb_images")


# Facebook serves different amounts of data depending on how it classifies the
# client. A plain browser user agent without cookies is refused outright, while
# crawler user agents receive a server-rendered page whose embedded JSON holds
# the full listing record rather than just the link-preview tags.
#
# Note what this means before changing it: Facebook's robots.txt allows named
# search-engine crawlers and disallows everything else, so presenting this
# string is claiming an identity the tool does not hold, and automated access
# is against Facebook's terms either way. Set DEEP_FETCH to False, or pass
# deep=False, to stay on the plain Open Graph path.
DEEP_FETCH_USER_AGENT = (
    "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
)

STANDARD_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

# Whether scrape() attempts the deep path before falling back.
DEEP_FETCH = True


def create_opener():
    ctx = ssl.create_default_context()
    cookie_jar = CookieJar()
    return urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(cookie_jar),
        urllib.request.HTTPSHandler(context=ctx),
        urllib.request.HTTPRedirectHandler(),
    )


def fetch_url(url, opener=None, retry=2, user_agent=None):
    if opener is None:
        opener = create_opener()

    headers = {
        "User-Agent": user_agent or STANDARD_USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "de-DE,de;q=0.9,en-US;q=0.8,en;q=0.7",
        "Accept-Encoding": "gzip, deflate",
        "Cache-Control": "no-cache",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Upgrade-Insecure-Requests": "1",
    }

    for attempt in range(retry + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            resp = opener.open(req, timeout=30)
            data = resp.read()
            if resp.headers.get("Content-Encoding") == "gzip":
                data = gzip.GzipFile(fileobj=io.BytesIO(data)).read()
            return {
                "html": data.decode("utf-8", errors="replace"),
                "url": resp.geturl(),
                "status": resp.status,
            }
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < retry:
                time.sleep(3 * (attempt + 1))
                continue
            return {"error": f"HTTP {e.code}", "url": url, "status": e.code, "html": ""}
        except Exception as e:
            if attempt < retry:
                time.sleep(2)
                continue
            return {"error": str(e), "url": url, "status": 0, "html": ""}


# ── HTML parsers ────────────────────────────────────────────

def extract_og_tags(html_content):
    tags = {}
    patterns = [
        r'<meta\s+property=["\']([^"\']+)["\']\s+content=["\']([^"\']*)["\']',
        r'<meta\s+content=["\']([^"\']*?)["\']\s+property=["\']([^"\']+)["\']',
        r'<meta\s+name=["\']([^"\']+)["\']\s+content=["\']([^"\']*)["\']',
    ]
    for i, pat in enumerate(patterns):
        for m in re.finditer(pat, html_content, re.IGNORECASE | re.DOTALL):
            g = m.groups()
            key, val = (g[1], g[0]) if i == 1 else (g[0], g[1])
            tags[key.lower()] = html.unescape(val)
    return tags


def extract_json_ld(html_content):
    results = []
    for m in re.finditer(
        r'<script\s+type=["\']application/ld\+json["\']\s*>(.*?)</script>',
        html_content, re.IGNORECASE | re.DOTALL,
    ):
        try:
            results.append(json.loads(m.group(1)))
        except json.JSONDecodeError:
            pass
    return results


def extract_embedded_data(html_content):
    data = {}

    # Price
    for pat in [
        r'"formatted_price"\s*:\s*\{[^}]*"text"\s*:\s*"([^"]+)"',
        r'"price"\s*:\s*"([^"]+)"',
        r'"amount"\s*:\s*"?(\d[\d.,]*)"?.*?"currency"\s*:\s*"([A-Z]{3})"',
        r'"listing_price"\s*:\s*\{[^}]*"amount"\s*:\s*"?(\d[\d.,]*)"?',
    ]:
        m = re.search(pat, html_content)
        if m:
            data["embedded_price"] = m.group(1)
            if m.lastindex and m.lastindex >= 2:
                data["embedded_currency"] = m.group(2)
            break

    # Title
    for pat in [
        r'"marketplace_listing_title"\s*:\s*"([^"]+)"',
        r'"listing_title"\s*:\s*"([^"]+)"',
    ]:
        m = re.search(pat, html_content)
        if m:
            data["embedded_title"] = m.group(1)
            break

    # Description
    for pat in [
        r'"redacted_description"\s*:\s*\{[^}]*"text"\s*:\s*"([^"]*(?:\\.[^"]*)*)"',
        r'"description"\s*:\s*\{[^}]*"text"\s*:\s*"([^"]*(?:\\.[^"]*)*)"',
    ]:
        m = re.search(pat, html_content)
        if m:
            data["embedded_description"] = m.group(1).encode().decode(
                "unicode_escape", errors="replace"
            )
            break

    # Location
    for pat in [
        r'"location_text"\s*:\s*\{[^}]*"text"\s*:\s*"([^"]+)"',
        r'"location_name"\s*:\s*"([^"]+)"',
    ]:
        m = re.search(pat, html_content)
        if m:
            data["embedded_location"] = m.group(1)
            break

    # Seller
    for pat in [
        r'"marketplace_listing_seller"\s*:\s*\{[^}]*"name"\s*:\s*"([^"]+)"',
        r'"seller_name"\s*:\s*"([^"]+)"',
        r'"actor_name"\s*:\s*"([^"]+)"',
    ]:
        m = re.search(pat, html_content)
        if m:
            data["embedded_seller"] = m.group(1)
            break

    # Seller join date / profile age
    for pat in [
        r'"join_date"\s*:\s*"([^"]+)"',
        r'"member_since"\s*:\s*"([^"]+)"',
        r'"created_time"\s*:\s*(\d+)',
    ]:
        m = re.search(pat, html_content)
        if m:
            data["seller_joined"] = m.group(1)
            break

    # Images from embedded JSON
    images = set()
    for pat in [
        r'"image"\s*:\s*\{[^}]*"uri"\s*:\s*"([^"]+)"',
        r'"scaled_image"\s*:\s*\{[^}]*"uri"\s*:\s*"([^"]+)"',
    ]:
        for m in re.finditer(pat, html_content):
            url = m.group(1).replace("\\/", "/")
            if "fbcdn.net" in url and url.startswith("http"):
                images.add(url)

    for m in re.finditer(
        r'(https?://scontent[^"\'\\<>\s]+\.(?:jpg|jpeg|png|webp)[^"\'\\<>\s]*)',
        html_content,
    ):
        url = m.group(1).replace("\\u0025", "%").replace("\\/", "/")
        images.add(url)

    if images:
        data["embedded_images"] = list(images)

    return data


def extract_all_images(html_content):
    images = []
    seen = set()

    # OG images
    for m in re.finditer(
        r'<meta\s+property=["\']og:image["\']\s+content=["\']([^"\']+)["\']',
        html_content, re.IGNORECASE,
    ):
        url = html.unescape(m.group(1))
        base = url.split("?")[0]
        if base not in seen:
            seen.add(base)
            images.append(url)

    # CDN images
    for pat in [
        r'(https?://scontent[a-z0-9-]*\.(?:xx\.)?fbcdn\.net/v/[^"\'\\<>\s]+)',
        r'(https?://external[a-z0-9-]*\.(?:xx\.)?fbcdn\.net/[^"\'\\<>\s]+)',
    ]:
        for m in re.finditer(pat, html_content):
            url = m.group(1).replace("\\u0025", "%").replace("\\/", "/").replace("&amp;", "&")
            if any(s in url for s in ["_s.jpg", "p50x50", "p60x60", "p100x100", "emoji", "rsrc.php"]):
                continue
            base = url.split("?")[0]
            if base not in seen:
                seen.add(base)
                images.append(url)

    return images


# ── Build unified listing ──────────────────────────────────

def build_listing(og_tags, json_ld, embedded, images, url):
    title = (
        og_tags.get("og:title")
        or embedded.get("embedded_title")
        or next((j.get("name") for j in json_ld if j.get("name")), None)
        or "Unknown"
    )
    title = re.sub(r'\s*[|–]\s*Facebook.*$', '', title).strip()
    title = re.sub(r'\s*-\s*(?:€|£|\$|CHF|USD|EUR|GBP)\s*[\d.,]+\s*$', '', title).strip()
    title = re.sub(r'\s*-\s*Facebook.*$', '', title).strip()

    description = (
        og_tags.get("og:description")
        or embedded.get("embedded_description")
        or next((j.get("description") for j in json_ld if j.get("description")), None)
        or ""
    )

    price_amount = (
        og_tags.get("product:price:amount")
        or og_tags.get("product:price")
        or embedded.get("embedded_price")
    )
    price_currency = (
        og_tags.get("product:price:currency")
        or embedded.get("embedded_currency")
        or "EUR"
    )

    location = embedded.get("embedded_location") or og_tags.get("og:locality") or ""
    seller = embedded.get("embedded_seller", "")
    seller_joined = embedded.get("seller_joined", "")

    image_urls = []
    seen_bases = set()
    for img in (images or []):
        base = img.split("?")[0]
        if base not in seen_bases:
            seen_bases.add(base)
            image_urls.append(img)
    og_image = og_tags.get("og:image")
    if og_image:
        ob = og_image.split("?")[0]
        if ob not in seen_bases:
            image_urls.insert(0, og_image)

    return {
        "title": title,
        "description": description,
        "price": price_amount,
        "currency": price_currency,
        "location": location,
        "seller": seller,
        "seller_joined": seller_joined,
        "url": og_tags.get("og:url") or url,
        "image_urls": image_urls,
        "image_count": len(image_urls),
        "condition": og_tags.get("product:condition", ""),
        "availability": og_tags.get("product:availability", ""),
        "category": og_tags.get("product:category", ""),
    }


# ── Image downloader ──────────────────────────────────────

def download_listing_images(image_urls, output_dir, max_images=15):
    os.makedirs(output_dir, exist_ok=True)
    opener = create_opener()
    downloaded = []

    for i, url in enumerate(image_urls[:max_images]):
        filepath = os.path.join(output_dir, f"image_{i+1:02d}.jpg")
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0",
                "Referer": "https://www.facebook.com/",
            })
            resp = opener.open(req, timeout=30)
            data = resp.read()
            if len(data) < 500:
                continue

            ext = ".jpg"
            if data[:4] == b'\x89PNG':
                ext = ".png"
            elif data[:4] == b'RIFF':
                ext = ".webp"

            filepath = os.path.join(output_dir, f"image_{i+1:02d}{ext}")
            with open(filepath, "wb") as f:
                f.write(data)
            downloaded.append(filepath)
        except Exception:
            pass

    return downloaded


# Backwards-compatible alias (pre-2.0 name)
download_images = download_listing_images


LOGIN_WALL_ERROR = (
    "Facebook requires a login for this listing (redirected to the login page)"
)
NO_LISTING_ERROR = "The page contained no listing data (removed, private or blocked)"


def _is_login_wall(result):
    """True when Facebook answered with its login or checkpoint page."""
    path = urllib.parse.urlsplit(result.get("url") or "").path
    return path.startswith(("/login", "/checkpoint"))


# ── Main entry ─────────────────────────────────────────────

def scrape(url, output_dir=None, save_html=False, download_images=True, deep=None):
    """Scrape a Facebook Marketplace listing. Returns dict with listing data.

    When ``deep`` is enabled the embedded JSON payload is parsed for the full
    structured record (creation time, sold state, coordinates, vehicle fields,
    complete photo set). If that payload is absent the Open Graph result is
    returned unchanged, so the deep path can only ever add information.
    """
    if output_dir is None:
        output_dir = default_image_dir()
    if deep is None:
        deep = DEEP_FETCH

    opener = create_opener()
    result = fetch_url(
        url, opener, user_agent=DEEP_FETCH_USER_AGENT if deep else None
    )

    # A refused deep attempt must not cost us the listing.
    if deep and (result.get("error") or _is_login_wall(result)):
        result = fetch_url(url, opener)

    if result.get("error"):
        return {"success": False, "error": result["error"], "url": url}

    # The login page arrives as HTTP 200. Without this check it would be
    # analyzed as an empty listing and get a meaningless trust score.
    if _is_login_wall(result):
        return {"success": False, "error": LOGIN_WALL_ERROR, "url": url}

    html_content = result["html"]
    final_url = result["url"]

    raw_html_path = None
    if save_html:
        os.makedirs(output_dir, exist_ok=True)
        raw_html_path = os.path.join(output_dir, "fb_raw.html")
        with open(raw_html_path, "w", encoding="utf-8") as f:
            f.write(html_content)

    og_tags = extract_og_tags(html_content)
    json_ld = extract_json_ld(html_content)
    embedded = extract_embedded_data(html_content)
    all_images = extract_all_images(html_content)
    listing = build_listing(og_tags, json_ld, embedded, all_images, final_url)

    deep_fields = None
    if deep:
        try:
            deep_fields = extract_deep_fields(html_content)
            listing = merge_into_listing(listing, deep_fields)
            all_images = listing.get("image_urls") or all_images
        except Exception:
            # Payload shapes change without notice; never let that lose the listing.
            deep_fields = None

    if (
        listing.get("title") in (None, "", "Unknown")
        and listing.get("price") is None
        and not listing.get("description")
    ):
        return {"success": False, "error": NO_LISTING_ERROR, "url": url}

    # Download images
    if all_images and download_images:
        listing["downloaded_images"] = download_listing_images(all_images, output_dir)

    return {
        "success": True,
        "url": url,
        "final_url": final_url,
        "raw_html_path": raw_html_path,
        "deep_data": bool(deep_fields),
        "listing": listing,
        "og_tags": og_tags,
        "json_ld": json_ld,
        "embedded": embedded,
        "deep": deep_fields,
    }
