# `repository.kanso` Agent Rules (`AGENTS.md`)

- Follow workspace rules in `../AGENTS.md` and `../docs/`.
- Keep `<info>`, `<checksum>`, and `<datadir>` pointing strictly to `https://kanso-project.github.io/`.
- Pass `--no-gpg-sign` on commits and `--no-sign` on tags.
- **Incremental Pages Assembly (`_repo_generator.py`):** `update_modules.yml` shallow-clones `kanso-project.github.io` into `prev_pages` and runs `python3 _repo_generator.py --previous-dir prev_pages --prefer-gh-release --output-dir dist_pages` (reusing unchanged ZIPs, adopting verified GitHub Release ZIPs for byte-for-byte SHA-256 parity, and deterministic ZIP/HTML timestamps; do not re-run `oxipng` on deploy).
- **Batched Dispatch & Path-Filtered CI:** Multi-addon releases trigger `repository_dispatch` (`types: [batch_update]`) or `workflow_dispatch` (`pins` JSON) so all channel pointers update in a single commit and single Pages deploy. Keep `.github/workflows/ci.yml` path-filtered to generator/tests/manifest changes so automated submodule bumps never trigger redundant CI.
