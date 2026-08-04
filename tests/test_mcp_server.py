#!/usr/bin/env python3
"""Tests for the MCP server layer (skipped when 'mcp' is not installed)."""

import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):
    pass

try:
    import mcp  # noqa: F401
    MCP_INSTALLED = True
except ImportError:
    MCP_INSTALLED = False

EXPECTED_TOOLS = [
    "fb_analyze_listing",
    "fb_scrape_listing",
    "fb_score_listing",
    "fb_compare_prices",
]


def _structured(result):
    """Unwrap structured content across MCP SDK versions."""
    if isinstance(result, tuple):  # SDK 1.x: (content, structured)
        data = result[1]
    else:  # SDK 2.x: CallToolResult
        data = result.structured_content
    if isinstance(data, dict) and set(data.keys()) == {"result"}:
        data = data["result"]
    return data


async def run_checks():
    from fb_analyzer.mcp_server import build_server

    mcp_server = build_server()
    passed = 0
    total = 3

    tools = await mcp_server.list_tools()
    names = sorted(t.name for t in tools)
    ok = names == sorted(EXPECTED_TOOLS)
    print(f"  {'✅' if ok else '❌'} tool registration: {names}")
    passed += ok

    good = await mcp_server.call_tool("fb_score_listing", {
        "title": "VW Golf 7 GTI 2.0 TSI DSG",
        "description": (
            "Baujahr 2018, 87.000 km, 245 PS, DSG Automatik, TÜV neu bis "
            "04/2028. Scheckheftgepflegt, Nichtraucherfahrzeug, unfallfrei."
        ),
        "price": 22900,
        "seller": "Max Mustermann",
        "seller_joined": "2019",
        "image_count": 5,
    })
    data = _structured(good)
    score = data["scam_score"]["score"]
    ok = data["success"] and score >= 70 and "Scam Score" in data["report_markdown"]
    print(f"  {'✅' if ok else '❌'} fb_score_listing good case: score {score} (expected ≥70)")
    passed += ok

    scam = await mcp_server.call_tool("fb_score_listing", {
        "title": "iPhone 15 Pro",
        "description": "Must sell today! WhatsApp only. Wire transfer.",
        "image_count": 0,
    })
    score = _structured(scam)["scam_score"]["score"]
    ok = score <= 40
    print(f"  {'✅' if ok else '❌'} fb_score_listing scam case: score {score} (expected ≤40)")
    passed += ok

    return passed, total


if __name__ == "__main__":
    print("\n🧪 MCP Server — Test Suite\n")
    if not MCP_INSTALLED:
        print("  ⏭️  'mcp' package not installed — skipping MCP server tests.")
        print("      (pip install fb-marketplace-analyzer[mcp] to enable)")
        sys.exit(0)

    passed, total = asyncio.run(run_checks())
    print(f"\nResults: {passed}/{total} passed")
    sys.exit(0 if passed == total else 1)
