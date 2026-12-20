# `repository.kanso` Documentation

- `repo/repository.kanso/addon.xml` (`v2.0.0`): Declares `xbmc.addon.repository` with 3 channels using gzip-compressed `addons.xml.gz` + SHA-256 verification (`<checksum verify="sha256">` and `<hashes>sha256</hashes>`):
  - `repo/` (unbounded — all Kodi versions): `repository.kanso`, `resource.images.studios.kanso.coloured`, `resource.images.studios.kanso.white`.
  - `omega/` (`minversion="20.9.1" maxversion="21.89.999"` — Kodi 21 Omega): `plugin.video.kanso`, `service.kanso`, `context.kanso`, `service.subtitles.kanso`, `service.scraper.kanso`, `metadata.anime.kanso`, `service.kanso.gatecrasher`, `service.kanso.megacloud`.
  - `piers/` (`minversion="21.90.701"` — Kodi 22 Piers): `plugin.video.kanso`, `service.kanso`, `context.kanso`, `service.subtitles.kanso`, `service.scraper.kanso`, `metadata.anime.kanso`, `service.kanso.gatecrasher`, `service.kanso.megacloud`.
- `.gitmodules`: Mounts upstream add-on repositories into `repo/`, `omega/`, and `piers/` by channel branch (`main`, `omega`, `piers`).
- `_repo_generator.py`: Builds clean per-channel ZIPs, `.zip.sha256` sidecars, `addons.xml.gz`, `addons.xml.gz.sha256`, `addons.xml.md5`, and nginx-style `index.html` into `dist_pages/` without committing binary ZIPs into git history.
- `_repo_rinse.sh`: Resets submodules and prunes local staged ZIPs (retaining latest `KEEP_VERSIONS=3`).
- `.github/workflows/update_modules.yml`: Concurrency-locked (`kanso-repo-publish`) workflow triggered by `repository_dispatch` (`types: [update]`), `workflow_dispatch`, or manifest changes; pins the dispatched submodule to its exact release tag, generates `dist_pages/`, and force-pushes a zero-bloat orphan build to `Kanso-Project/kanso-project.github.io`.
- `tests/test_addon_integrity.py`: Validates `repo/repository.kanso/addon.xml`, `.gitmodules` channel matrix, Kodi 21/22 `<dir>` bounds, and `_repo_generator.py` end-to-end output.
