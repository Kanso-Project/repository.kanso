# `repository.kanso` Documentation

- `addon.xml`: Declares `xbmc.addon.repository` pointing to `https://kanso-project.github.io/addons.xml` and `addons.xml.md5`.
- `tests/test_addon_integrity.py`: Validates `addon.xml` schema, GitHub Pages URLs, icon/logo existence, and `news.txt` divider widths.
