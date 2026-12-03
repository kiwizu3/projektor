#!/usr/bin/env python3
"""Bake the workspace slug into the downloaded Projektor web bundle.

The release artifact's web app reads its workspace slug from the build-time
env var PUBLIC_WORKSPACE_SLUG, which the release build does not set. Pages
therefore pass `workspaceSlug = undefined` to their islands, and islands that
guard on it (notably IssueDetail's member list, which feeds the Assignee
dropdown) silently skip their fetch and render display-only.

The Worker already resolves the workspace from the Host subdomain
(WORKSPACE_SUBDOMAIN_ROUTING=true), so the API calls themselves work without
the header — only the client-side guards need the slug. This script patches
the two places the slug appears in the built HTML:

  * island props:  "workspaceSlug":[0]  ->  "workspaceSlug":[0,"<slug>"]
    (Astro serialises a string prop as [0, value]; [0] alone is undefined)
  * the issue-page prefetch script:  const workspaceSlug = undefined;
    ->  const workspaceSlug = "<slug>";

Slug comes from WORKSPACE_SLUG (default "projektor", matching
DEFAULT_WORKSPACE_SLUG in wrangler.jsonc). Exits non-zero if nothing was
patched, so a future upstream format change fails the build loudly instead
of silently deploying an unpatched bundle.
"""

import os
import sys
from pathlib import Path

SLUG = os.environ.get("WORKSPACE_SLUG", "projektor")
WEB_DIR = Path(__file__).resolve().parent.parent / "vendor" / "web"

PROP_OLD = "&quot;workspaceSlug&quot;:[0]"
PROP_NEW = f'&quot;workspaceSlug&quot;:[0,&quot;{SLUG}&quot;]'
SCRIPT_OLD = "const workspaceSlug = undefined;"
SCRIPT_NEW = f'const workspaceSlug = "{SLUG}";'


def main() -> int:
    if not WEB_DIR.is_dir():
        print(f"vendor/web not found at {WEB_DIR}; nothing to patch", file=sys.stderr)
        return 1
    props_patched = 0
    scripts_patched = 0
    props_baked = 0
    scripts_baked = 0
    for html_file in sorted(WEB_DIR.rglob("*.html")):
        text = html_file.read_text(encoding="utf-8")
        updated = text
        n_props = updated.count(PROP_OLD)
        if n_props:
            updated = updated.replace(PROP_OLD, PROP_NEW)
            props_patched += n_props
        n_scripts = updated.count(SCRIPT_OLD)
        if n_scripts:
            updated = updated.replace(SCRIPT_OLD, SCRIPT_NEW)
            scripts_patched += n_scripts
        # A from-source build (bundle/) bakes the slug in at build time via
        # PUBLIC_WORKSPACE_SLUG, so there is nothing to patch — count the
        # already-baked occurrences (in the pre-patch text) and pass as a
        # no-op instead of failing.
        props_baked += text.count(PROP_NEW)
        scripts_baked += text.count(SCRIPT_NEW)
        if updated != text:
            html_file.write_text(updated, encoding="utf-8")
            print(f"patched {html_file.relative_to(WEB_DIR)}: "
                  f"{n_props} prop(s), {n_scripts} script(s)")
    total = props_patched + scripts_patched
    print(f"workspace slug {SLUG!r}: {props_patched} island prop(s), "
          f"{scripts_patched} prefetch script(s) patched; "
          f"{props_baked} prop(s), {scripts_baked} script(s) already baked")
    if total == 0 and (props_baked == 0 and scripts_baked == 0):
        print("ERROR: nothing patched and no baked slug found — upstream bundle "
              "format may have changed; refusing to deploy unpatched", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
