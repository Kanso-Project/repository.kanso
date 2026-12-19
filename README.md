# Kanso Project Repository (`repository.kanso`)

Official multi-channel Kodi repository aggregator (**`v2.0.0`**, SHA-256 verified) for the **Kanso-Project** ecosystem, automatically routing Kodi clients to gzip-compressed manifests hosted on GitHub Pages at **`https://kanso-project.github.io/`**.

## Channels (`v2.0.0`)

- **`repo/` (Universal — all Kodi versions):** `repository.kanso`, `resource.images.studios.kanso.coloured`, `resource.images.studios.kanso.white`.
- **`omega/` (Kodi 21 Omega, `20.9.1`–`21.89.999`):** `plugin.video.kanso`, `plugin.autowidget.kanso`, `service.kanso`, `service.scraper.kanso`, `service.kanso.megacloud`, `context.kanso`, `service.subtitles.kanso`, `metadata.anime.kanso`, and `service.kanso.flaresolverr` *(experimental Linux-only PoC)*.
- **`piers/` (Kodi 22 Piers, `>= 21.90.701`):** `plugin.video.kanso`, `plugin.autowidget.kanso`, `service.kanso`, `service.scraper.kanso`, `service.kanso.megacloud`, `context.kanso`, `service.subtitles.kanso`, and `metadata.anime.kanso`.

## Kodi File Manager Installation

1. Open Kodi → **Settings** → **File Manager** → **Add source** → **`https://kanso-project.github.io/`** (name: **`kanso`**).
2. Go to **Settings** → **Add-ons** → **Install from zip file** → **`kanso`** → **`repository.kanso-2.0.0.zip`**.
3. Select **Install from repository** → **Kanso Project Repository**.

## Development & Verification

```bash
ruff check --select E9,F63,F7,F82,F811,F405,F541 _repo_generator.py tests
python3 -W default -m pytest tests -v
```

See [AGENTS.md](AGENTS.md), [docs/README.md](docs/README.md), and [`Kanso-Project/development.kanso`](https://github.com/Kanso-Project/development.kanso).

## License

Licensed under **GPL-3.0-or-later** (see [LICENSE.txt](LICENSE.txt)).
