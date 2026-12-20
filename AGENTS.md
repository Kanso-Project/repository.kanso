# `repository.kanso` Agent Rules (`AGENTS.md`)

> **Master Rules:** Follow [`../development.kanso/AGENTS.md`](../development.kanso/AGENTS.md) ([GitHub](https://github.com/Kanso-Project/development.kanso/blob/main/AGENTS.md)). Place optional machine-local notes in gitignored `AGENTS.local.md`.

## 1. Standalone Verification & Test Commands

```bash
ruff check --select E9,F63,F7,F82,F811,F405,F541 _repo_generator.py tests
python3 -W default -m pytest tests -v
python3 -m compileall -q _repo_generator.py tests
```

## 2. Purpose & Extension Points (`repo/repository.kanso/addon.xml`)

- **Add-on ID:** `repository.kanso` (*Kanso Project Repository*, `v2.0.0`, universal `repo/` channel).
- **Extension:** `xbmc.addon.repository` declaring 3 gzip-compressed, SHA-256-verified channels hosted on `https://kanso-project.github.io/`:
  - `repo/` (all Kodi versions): `repository.kanso`, `resource.images.studios.kanso.coloured`, `resource.images.studios.kanso.white`.
  - `omega/` (`minversion="20.9.1" maxversion="21.89.999"`): 9 Omega add-ons (`plugin.video.kanso`, `plugin.autowidget.kanso`, `service.kanso`, `service.scraper.kanso`, `service.kanso.megacloud`, `context.kanso`, `service.subtitles.kanso`, `metadata.anime.kanso`, `service.kanso.gatecrasher`).
  - `piers/` (`minversion="21.90.701"`): 9 Piers add-ons (`plugin.video.kanso`, `plugin.autowidget.kanso`, `service.kanso`, `service.scraper.kanso`, `service.kanso.megacloud`, `context.kanso`, `service.subtitles.kanso`, `metadata.anime.kanso`, `service.kanso.gatecrasher`).

## 3. Dependency (`C-27`) & Hosting Contracts

- **`<requires>`:** Strictly `xbmc.addon` (`12.0.0`). Zero internal add-on dependencies.
- **Don't** point `<info>`, `<checksum>`, or `<datadir>` at custom domains or mutate `kanso-project.github.io` manually.
- **Do** keep all repository URLs strictly under `https://kanso-project.github.io/` and deploy strictly through `.github/workflows/update_modules.yml`.

## 4. Key Entrypoints & Workflows

- `_repo_generator.py`: Incremental multi-channel assembler (`--previous-dir prev_pages --prefer-gh-release --output-dir dist_pages`) generating `addons.xml`, `addons.xml.gz`, `.sha256`, `.md5`, nginx-style `index.html`, and adopting verified GitHub Release ZIPs.
- `.github/workflows/update_modules.yml`: Handles `repository_dispatch` (`update`, `batch_update`) and `workflow_dispatch`, commits pinned submodule tags, and pushes an orphan build to `kanso-project.github.io`.
- `.github/workflows/ci.yml`: Path-filtered so automated submodule bumps do not trigger redundant CI runs.

## 5. Repository Invariants (Don't / Do)

- **Submodule Pin Safety:** **Don't** blindly commit dirty submodule working checkouts (stale checkouts after `git pull` can silently downgrade released tags). **Do** verify every submodule SHA against `origin` tags or run `git submodule update` to sync local checkouts to `HEAD`, and stage explicit file paths when committing doc-only edits.
- **Bytecode Hygiene:** **Don't** commit `__pycache__/` or `*.pyc` artifacts. **Do** keep `repo/repository.kanso/changelog.txt` and `LICENSE.txt` LF, no BOM, `0644`.
- **Git Signing:** Pass `--no-gpg-sign` on `git commit` and `--no-sign` on `git tag` in automated environments without GPG access.

See [README.md](README.md) and [docs/README.md](docs/README.md).
