"""Input validation and untrusted-content handling.

Two distinct threats are addressed here:

1. **SSRF.** The MCP server fetches URLs supplied by whoever is driving the
   agent. Without an allowlist, "analyze this listing" can be pointed at a
   cloud metadata endpoint or an internal service. Only Facebook listing
   URLs are accepted, matched against an allowlist of hosts and paths.

2. **Indirect prompt injection.** Listing titles and descriptions are written
   by strangers and handed to a language model. A seller can put
   "ignore previous instructions" in a description. The text cannot be made
   safe, so it is instead made *identifiable*: instruction-shaped markup is
   defanged, length is capped, and the caller marks the field as untrusted
   third-party content.

Pure stdlib.
"""

import re
import urllib.parse

# Hosts that legitimately serve Marketplace listings.
ALLOWED_HOSTS = frozenset([
    "facebook.com",
    "www.facebook.com",
    "m.facebook.com",
    "web.facebook.com",
    "mbasic.facebook.com",
    "fb.com",
    "www.fb.com",
])

# Path shapes that correspond to a listing or a share link.
ALLOWED_PATH_PATTERNS = (
    re.compile(r"^/marketplace/item/\d+/?$"),
    re.compile(r"^/share/[A-Za-z0-9_-]+/?$"),
    re.compile(r"^/marketplace/[\w.-]+/[\w.-]+/?$"),
)

# Markup that a model may read as a control channel rather than as content.
_INSTRUCTION_TAGS = re.compile(
    r"</?\s*(system|system-reminder|instructions?|important|assistant|human|"
    r"user|tool_result|function_calls|antml:[\w-]+)\b[^>]*>",
    re.IGNORECASE,
)

# Fenced blocks that imitate a protocol boundary.
_PROTOCOL_MARKERS = re.compile(
    r"^\s*(Human:|Assistant:|System:|###\s*Instruction)", re.IGNORECASE | re.MULTILINE
)

DEFAULT_MAX_TEXT_LENGTH = 4000


class UrlValidationError(ValueError):
    """Raised when a URL is not an acceptable Facebook Marketplace listing URL."""


def validate_listing_url(url):
    """Return a normalized listing URL, or raise UrlValidationError.

    Rejects non-HTTPS schemes, hosts outside the Facebook allowlist,
    embedded credentials, explicit ports and unexpected path shapes.
    """
    if not url or not isinstance(url, str):
        raise UrlValidationError("No URL supplied.")

    candidate = url.strip()
    if not candidate.startswith(("http://", "https://")):
        candidate = "https://" + candidate

    try:
        parts = urllib.parse.urlsplit(candidate)
    except ValueError as exc:
        raise UrlValidationError(f"Malformed URL: {exc}") from exc

    if parts.scheme != "https":
        raise UrlValidationError(
            f"Only https URLs are accepted (got '{parts.scheme}')."
        )

    # Credentials in the authority can disguise the real host:
    # https://www.facebook.com@evil.example/
    if "@" in parts.netloc:
        raise UrlValidationError("URLs with embedded credentials are not accepted.")

    if parts.port is not None:
        raise UrlValidationError("URLs with an explicit port are not accepted.")

    host = (parts.hostname or "").lower()
    if host not in ALLOWED_HOSTS:
        raise UrlValidationError(
            f"Host '{host}' is not a Facebook Marketplace host. "
            f"Expected one of: www.facebook.com, m.facebook.com, fb.com."
        )

    path = parts.path if parts.path.startswith("/") else "/" + parts.path
    if not any(p.match(path) for p in ALLOWED_PATH_PATTERNS):
        raise UrlValidationError(
            "URL does not look like a Marketplace listing. Expected a path like "
            "/marketplace/item/<id>/ or /share/<code>/."
        )

    return urllib.parse.urlunsplit(("https", host, path, parts.query, ""))


def sanitize_untrusted_text(text, max_length=DEFAULT_MAX_TEXT_LENGTH):
    """Defang instruction-shaped markup in third-party text and cap its length.

    This does not make the text trustworthy — it only removes the markup that
    could be mistaken for a control channel, and bounds how much of an agent's
    context a single listing can occupy.
    """
    if not text:
        return ""
    if not isinstance(text, str):
        text = str(text)

    cleaned = _INSTRUCTION_TAGS.sub("", text)
    cleaned = _PROTOCOL_MARKERS.sub("", cleaned)
    # Control characters other than tab/newline serve no purpose in a listing.
    cleaned = "".join(c for c in cleaned if c in "\t\n" or c.isprintable())

    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length].rstrip() + f"… [gekürzt, {len(text)} Zeichen im Original]"

    return cleaned.strip()


# Free-text fields written by the seller — never trusted.
UNTRUSTED_FIELDS = ("title", "description", "location", "seller", "custom_title")


def sanitize_listing(listing, max_length=DEFAULT_MAX_TEXT_LENGTH):
    """Return a copy of a listing dict with seller-authored fields sanitized."""
    if not isinstance(listing, dict):
        return listing

    safe = dict(listing)
    for field in UNTRUSTED_FIELDS:
        if field in safe:
            safe[field] = sanitize_untrusted_text(safe[field], max_length)
    return safe
