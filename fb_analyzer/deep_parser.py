"""Deep extraction from the embedded JSON payload of a listing page.

Facebook renders listing pages from Relay, and ships the query results as
JSON inside ``<script type="application/json" data-sjs>`` blocks. That payload
carries far more than the Open Graph tags used for link previews: creation
time, sold/pending state, structured condition, precise coordinates,
delivery options, the full photo set and — for cars — make, model, odometer,
transmission, fuel and colour as discrete fields.

Two design notes:

* **Predicate walk, not a fixed path.** The nesting depth of the interesting
  object varies between page renders, so this walks every decoded blob and
  picks objects by shape (``marketplace_listing_title`` plus an ``id``).
  Hardcoded index paths break on the next deploy.
* **Degrades quietly.** When the payload carries no listing object — which is
  what a request gets when Facebook decides to serve the thin variant — the
  functions return ``None`` and the caller keeps the Open Graph result.

How much of this payload a given request receives depends on how Facebook
classifies the client; see ``scraper.DEEP_FETCH_USER_AGENT``.

Pure stdlib.
"""

import json
import re

_JSON_SCRIPT_RE = re.compile(
    r'<script[^>]*type="application/json"[^>]*>(.*?)</script>',
    re.DOTALL | re.IGNORECASE,
)

# Fields worth lifting out of the raw listing object, grouped by concern.
_STATUS_FIELDS = (
    "creation_time", "is_sold", "is_pending", "is_live", "is_hidden",
    "condition", "listing_inventory_type", "inventory_count",
)

_VEHICLE_FIELDS = {
    "vehicle_make_display_name": "make",
    "vehicle_model_display_name": "model",
    "vehicle_trim_display_name": "trim",
    "vehicle_transmission_type": "transmission_raw",
    "vehicle_fuel_type": "fuel_type_raw",
    "vehicle_exterior_color": "exterior_color",
    "vehicle_interior_color": "interior_color",
    "vehicle_condition": "vehicle_condition",
    "vehicle_title_status": "title_status",
    "vehicle_number_of_owners": "number_of_owners",
    "vehicle_seller_type": "seller_type",
    "dealership_name": "dealership_name",
}


def iter_json_blobs(html):
    """Yield every decoded JSON script block on the page."""
    for match in _JSON_SCRIPT_RE.finditer(html or ""):
        try:
            yield json.loads(match.group(1))
        except (json.JSONDecodeError, ValueError):
            continue


def _walk(node):
    """Yield every dict nested anywhere inside node."""
    stack = [node]
    while stack:
        current = stack.pop()
        if isinstance(current, dict):
            yield current
            stack.extend(current.values())
        elif isinstance(current, list):
            stack.extend(current)


def find_listing_object(html):
    """Return the richest listing object in the payload, or None.

    Several partial copies of a listing can appear in one page; the one with
    the most fields is the fully hydrated record.
    """
    candidates = [
        obj
        for blob in iter_json_blobs(html)
        for obj in _walk(blob)
        if obj.get("marketplace_listing_title") and obj.get("id")
    ]
    return max(candidates, key=len) if candidates else None


def _text_of(value):
    """Unwrap Facebook's {'text': ...} envelope."""
    if isinstance(value, dict):
        return value.get("text")
    return value


def extract_deep_fields(html):
    """Extract the structured listing record from a page, or None.

    Returns a flat dict with only the keys that carried a value, so callers
    can merge it over an Open Graph result without erasing anything.
    """
    raw = find_listing_object(html)
    if not raw:
        return None

    deep = {"listing_id": raw.get("id")}

    title = raw.get("marketplace_listing_title") or raw.get("custom_title")
    if title:
        deep["title"] = title

    description = _text_of(raw.get("redacted_description")) or _text_of(raw.get("description"))
    if description:
        deep["description"] = description

    price = raw.get("listing_price") or {}
    if isinstance(price, dict):
        if price.get("amount"):
            deep["price"] = price["amount"]
        if price.get("currency"):
            deep["currency"] = price["currency"]

    for field in _STATUS_FIELDS:
        if raw.get(field) is not None:
            deep[field] = raw[field]

    location = raw.get("location") or {}
    if isinstance(location, dict):
        if location.get("latitude") is not None:
            deep["latitude"] = location["latitude"]
            deep["longitude"] = location.get("longitude")
        geo = location.get("reverse_geocode_detailed") or {}
        if isinstance(geo, dict):
            if geo.get("postal_code_trimmed"):
                deep["postal_code"] = geo["postal_code_trimmed"]
            if geo.get("country_alpha_two"):
                deep["country"] = geo["country_alpha_two"]

    location_text = _text_of(raw.get("location_text"))
    if location_text:
        deep["location"] = location_text

    if raw.get("delivery_types"):
        deep["delivery_types"] = raw["delivery_types"]

    # Seller-supplied structured attributes, e.g. condition.
    attributes = {}
    for attr in raw.get("attribute_data") or []:
        if isinstance(attr, dict) and attr.get("attribute_name"):
            attributes[attr["attribute_name"]] = attr.get("value") or attr.get("label")
    if attributes:
        deep["attributes"] = attributes

    photos = []
    for photo in raw.get("listing_photos") or []:
        if isinstance(photo, dict):
            uri = (photo.get("image") or {}).get("uri")
            if uri:
                photos.append(uri)
    if photos:
        deep["image_urls"] = photos
        deep["image_count"] = len(photos)

    vehicle = {}
    for source, target in _VEHICLE_FIELDS.items():
        if raw.get(source):
            vehicle[target] = raw[source]

    odometer = raw.get("vehicle_odometer_data") or {}
    if isinstance(odometer, dict) and odometer.get("value") is not None:
        vehicle["odometer_value"] = odometer["value"]
        vehicle["odometer_unit"] = odometer.get("unit")

    if vehicle:
        deep["vehicle"] = vehicle

    return deep


def merge_into_listing(listing, deep):
    """Overlay deep fields onto an Open Graph listing without losing data.

    Structured values win over text scraped from preview tags, but a field is
    only replaced when the deep payload actually carries something.
    """
    if not deep:
        return listing

    merged = dict(listing)
    merged["deep_data"] = True

    for key in ("title", "description", "price", "currency", "location", "listing_id"):
        if deep.get(key):
            merged[key] = deep[key]

    # More photos than the preview tags expose.
    if deep.get("image_urls") and len(deep["image_urls"]) > len(merged.get("image_urls") or []):
        merged["image_urls"] = deep["image_urls"]
        merged["image_count"] = len(deep["image_urls"])

    for key in (
        "creation_time", "is_sold", "is_pending", "condition", "latitude",
        "longitude", "postal_code", "country", "delivery_types", "attributes",
        "vehicle",
    ):
        if deep.get(key) is not None:
            merged[key] = deep[key]

    return merged
