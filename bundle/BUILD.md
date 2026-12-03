# bundle/ — locally built Projektor bundle (v0.11.4-custom.1)

This directory holds a Projektor build made **from source** on a local machine,
instead of the upstream release artifact. It exists because the deployed app
carries local changes that are not in any upstream release:

- Assignee field on the "New issue" form (assignee at creation)
- Project tabs scoped to the current project (`?project=` / `?projectId=`)
- Sidebar "All Projects" (`/issues`, unfiltered)
- Project colours (nullable `color` column + picker + tinted badges/refs)

## How it was produced

Source: `TAJD/projektor` at v0.11.4, plus the local changes in
`../patches/source-changes.patch` (applied as working-tree edits in the source
checkout; the source repo has no remote to push them to, so the patch file is
the record — re-apply it to a clean v0.11.4 checkout to reproduce).

Build (from the source repo root):

```bash
PUBLIC_WORKSPACE_SLUG=projektor bash scripts/build-release.sh v0.11.4-custom.1
```

That runs `pnpm --filter @projektor/web build` and the API dry-run bundle, and
stages `worker.js`, `web/`, `migrations/` under `dist/release-stage/`. Those
three were copied here verbatim.

- Web tests at build time: 89 files, 1074 tests, all passed.
- API tests at build time: all passed (see the deploy commit message).
- Type-check (`pnpm turbo type-check`) and lint (`pnpm lint`) green.

## What cf-build.sh does with this

If `bundle/` exists, `cf-build.sh` copies it over `vendor/` instead of
downloading the release named in `projektor.version`. The two HTML patch
scripts still run afterwards:

- `patch-web-slug.py` — the slug is already baked in by the build
  (`PUBLIC_WORKSPACE_SLUG=projektor`), so it verifies the baked slug is
  present everywhere and passes as a no-op. It still fails if neither the old
  nor the new pattern is found (upstream format change).
- `patch-web-ui.py` — Poppins font + GAMES logo, unchanged.

## Migrations

`bundle/migrations/` is the full set from `packages/db/migrations`, including
`0083_project_color.sql` (`ALTER TABLE projects ADD COLUMN color TEXT`).
`wrangler d1 migrations apply` (via `cf-deploy.sh`) applies any not yet in
`d1_migrations`; 0083 was also applied to production D1 directly at deploy
time (Workers Builds does not run migrations) and its tracking row inserted —
see the deploy commit message.

## Rebuilding

To rebuild after changing the source: re-run the build command above, copy
`dist/release-stage/{worker.js,web,migrations}` over this directory, update
the version string, and re-generate `../patches/source-changes.patch` from the
source checkout (`git diff HEAD` with new files added via `git add -N`).
