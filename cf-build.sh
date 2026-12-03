#!/usr/bin/env bash
# Fetch the projektor release named in ./projektor.version into ./vendor,
# OR lay the locally built bundle/ over vendor/ when it exists.
#
# bundle/ is a from-source build (see bundle/BUILD.md): it carries local
# changes that are in no upstream release (assignee at creation, scoped
# project tabs, sidebar "All Projects", project colours). When bundle/ is
# present it wins — the release download is skipped entirely. When it is
# absent (e.g. a fresh button-clone), the pinned release is downloaded as
# before.
#
# wrangler.jsonc names this as build.command, so every `wrangler deploy --config
# wrangler.jsonc` (the Deploy button's deploy step, CI's dry-run) fetches the release
# first. It only fetches: deploying from here re-ran this script through wrangler's
# own build step (PROJ-1073). cf-deploy.sh does the deploy, migrations and secret.
set -euo pipefail

REPO="${PROJEKTOR_REPO:-TAJD/projektor}"
VERSION="${PROJEKTOR_VERSION:-$(cat projektor.version 2>/dev/null || echo latest)}"

if [ -f bundle/worker.js ] && [ -d bundle/web ] && [ -d bundle/migrations ]; then
	echo "==> Using locally built bundle/ (see bundle/BUILD.md) — skipping release download"
	rm -rf vendor && mkdir -p vendor
	cp bundle/worker.js vendor/worker.js
	cp -r bundle/web vendor/web
	cp -r bundle/migrations vendor/migrations
else
	if [ -d bundle ] && [ "$(ls -A bundle 2>/dev/null | grep -v BUILD.md)" ]; then
		echo "ERROR: bundle/ exists but is missing worker.js, web/ or migrations/ — refusing to deploy a partial bundle" >&2
		exit 1
	fi
	echo "==> Fetching projektor $VERSION from $REPO"
	rm -rf vendor && mkdir -p vendor
	if [ "$VERSION" = "latest" ]; then
		VERSION="$(curl -fsSIL -o /dev/null -w '%{url_effective}' "https://github.com/$REPO/releases/latest")"
		VERSION="${VERSION##*/}"
		echo "==> latest is $VERSION"
	fi
	TMP="$(mktemp -d)"
	curl -fsSL -o "$TMP/projektor.tar.gz" "https://github.com/$REPO/releases/download/$VERSION/projektor-$VERSION.tar.gz"
	tar -xzf "$TMP/projektor.tar.gz" -C vendor
	rm -rf "$TMP"
fi

# The release web bundle was built without PUBLIC_WORKSPACE_SLUG, so pages pass
# workspaceSlug=undefined to their islands and the issue page's Assignee
# dropdown (which needs the member list) renders display-only. Bake the slug
# into the built HTML; the script fails the build if the bundle format changed.
echo "==> Baking workspace slug into the web bundle"
python3 ./scripts/patch-web-slug.py

# Kavinda's branding: Poppins font + GAMES logo as the product mark.
# Runs after the slug patch; fails the build if the bundle format changed.
echo "==> Applying branding (Poppins font + logo) to the web bundle"
python3 ./scripts/patch-web-ui.py
