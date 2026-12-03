#!/usr/bin/env python3
"""Apply Kavinda's branding to the downloaded Projektor web bundle.

The release artifact's web app is prebuilt (no PUBLIC_WORKSPACE_SLUG, no
branding hooks), so this patches the built HTML after cf-build.sh downloads
it — the same approach as scripts/patch-web-slug.py. Two changes:

  1. Font — inject a Google Fonts Poppins stylesheet link plus a small
     <style> override into every real page's <head>. The override re-points
     the app's --font-family-sans custom property (which --font-sans chains
     from, and which the built CSS sets on body) at Poppins, with a plain
     body font-family rule as a backstop.
  2. Logo — copy assets/logo.png + assets/favicon.png into the bundle and
     swap the topbar's text "P" brand mark (<span class="brand-mark">P</span>)
     for <img src="/logo.png">. The "Projektor" wordmark next to it is kept.

Exits non-zero if the logo assets are missing, if no page got the font
injection, if fewer than 10 pages got the logo swap (15 expected), or if any
brand-mark markup survives — so a future upstream format change fails the
build loudly instead of silently deploying unbranded.
"""

import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "vendor" / "web"
ASSETS_DIR = ROOT / "assets"

BRAND_OLD = '<span class="brand-mark">P</span>'
BRAND_NEW = '<img src="/logo.png" class="brand-logo" alt="" width="80" height="109">'
MARKER = "<!-- kuse-branding -->"

HEAD_SNIPPET = """<!-- kuse-branding: Poppins + logo (scripts/patch-web-ui.py) -->
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700&display=swap" rel="stylesheet">
<link rel="icon" type="image/png" href="/favicon.png">
<style>
:root{--font-family-sans:'Poppins',system-ui,-apple-system,'Segoe UI',sans-serif!important}
body{font-family:'Poppins',system-ui,-apple-system,'Segoe UI',sans-serif}
.topbar-brand img.brand-logo{height:1.75rem;width:auto;display:block;border-radius:4px}
</style>
"""

MIN_BRAND_SWAPS = 10


def main() -> int:
    if not WEB_DIR.is_dir():
        print(f"vendor/web not found at {WEB_DIR}; nothing to patch", file=sys.stderr)
        return 1
    for name in ("logo.png", "favicon.png"):
        src = ASSETS_DIR / name
        if not src.is_file():
            print(f"ERROR: branding asset missing: {src}", file=sys.stderr)
            return 1
        shutil.copyfile(src, WEB_DIR / name)
        print(f"copied assets/{name} -> vendor/web/{name} "
              f"({src.stat().st_size} bytes)")

    fonts_patched = 0
    brand_swaps = 0
    skipped = 0
    for html_file in sorted(WEB_DIR.rglob("*.html")):
        text = html_file.read_text(encoding="utf-8")
        if "</head>" not in text:
            # e.g. projects/index.html is a bare redirect stub, not a page
            skipped += 1
            continue
        if MARKER in text:
            print(f"ERROR: {html_file} already contains branding snippet",
                  file=sys.stderr)
            return 1
        updated = text.replace("</head>", HEAD_SNIPPET + "</head>", 1)
        fonts_patched += 1
        n_brand = updated.count(BRAND_OLD)
        if n_brand:
            updated = updated.replace(BRAND_OLD, BRAND_NEW)
            brand_swaps += n_brand
        if updated != text:
            html_file.write_text(updated, encoding="utf-8")
            print(f"patched {html_file.relative_to(WEB_DIR)}: "
                  f"font injected, {n_brand} logo swap(s)")

    print(f"branding: {fonts_patched} page(s) got Poppins, "
          f"{brand_swaps} logo swap(s), {skipped} stub(s) skipped")
    if fonts_patched == 0:
        print("ERROR: no page got the font injection", file=sys.stderr)
        return 1
    if brand_swaps < MIN_BRAND_SWAPS:
        print(f"ERROR: only {brand_swaps} logo swap(s), expected at least "
              f"{MIN_BRAND_SWAPS} — upstream markup may have changed",
              file=sys.stderr)
        return 1
    leftovers = [str(p) for p in WEB_DIR.rglob("*.html")
                 if BRAND_OLD in p.read_text(encoding="utf-8")]
    if leftovers:
        print(f"ERROR: unpatched brand-mark markup left in: {leftovers}",
              file=sys.stderr)
        return 1
    missing_font = [str(p) for p in WEB_DIR.rglob("*.html")
                    if "</head>" in p.read_text(encoding="utf-8")
                    and "Poppins" not in p.read_text(encoding="utf-8")]
    if missing_font:
        print(f"ERROR: pages missing Poppins after patch: {missing_font}",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
