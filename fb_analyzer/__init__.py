"""fb-marketplace-analyzer — Analyze Facebook Marketplace listings.

Scam scoring, market price comparison, vehicle detail extraction and image
download from public listing pages. Pure Python stdlib — no dependencies.

The optional MCP server (``fb-marketplace-mcp``) exposes the analyzer to
AI tools like Claude, Cursor and other MCP clients:
``pip install fb-marketplace-analyzer[mcp]``
"""

__version__ = "2.2.1"

from fb_analyzer.analyzer import analyze
from fb_analyzer.price_comparator import compare_prices
from fb_analyzer.scam_scorer import calculate_scam_score
from fb_analyzer.scraper import scrape

__all__ = ["analyze", "calculate_scam_score", "compare_prices", "scrape", "__version__"]
