#!/usr/bin/env python3
"""Multi-channel Kodi repository generator for Kanso-Project (repo / omega / piers)."""

import argparse
import datetime
import gzip
import hashlib
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

_FIXED_ZIP_DT = (2026, 1, 1, 0, 0, 0)
_FIXED_INDEX_MTIME = datetime.datetime(2026, 1, 1, 0, 0, 0, tzinfo=datetime.timezone.utc).timestamp()
_GH_ORG = "Kanso-Project"

CHANNELS = ("repo", "omega", "piers")
CHANNEL_TITLES = {
    "repo": "Universal (All Kodi Versions)",
    "omega": "Kodi 21 (Omega)",
    "piers": "Kodi 22 (Piers)",
}
EXCLUDE_DIRS = frozenset({
    ".git",
    ".github",
    ".agents",
    ".gemini",
    ".pytest_cache",
    ".ruff_cache",
    ".benchmarks",
    ".idea",
    "__pycache__",
    "tests",
    "docs",
    "extras",
    "teamwork",
    "scratch",
    "dist",
    "dist_pages",
    "venv",
})
EXCLUDE_FILES = frozenset({
    ".gitignore",
    ".gitmodules",
    ".DS_Store",
    "thumbs.db",
    "pyproject.toml",
    "requirements-dev.txt",
    "AGENTS.md",
    "WORKSPACE_AGENTS.md",
    "AGENTS.local.md",
})


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _md5_bytes(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


def _format_nginx_entry(name: str, is_dir: bool, size_bytes: int = 0, mtime: float | None = None) -> str:
    dt = (
        datetime.datetime.now(datetime.timezone.utc)
        if mtime is None
        else datetime.datetime.fromtimestamp(mtime, datetime.timezone.utc)
    )
    dt_str = dt.strftime("%d-%b-%Y %H:%M")
    display_name = name + ("/" if is_dir and not name.endswith("/") else "")
    padding = max(1, 55 - len(display_name))
    size_str = "-" if is_dir else str(size_bytes)
    size_padding = max(1, 20 - len(size_str))
    return (
        f'<a href="{display_name}">{display_name}</a>'
        + (" " * padding)
        + dt_str
        + (" " * size_padding)
        + size_str
    )


def _write_dir_index(folder_path: str, rel_title: str, deterministic: bool = True) -> None:
    entries = ['<a href="../">../</a>']
    for item in sorted(os.listdir(folder_path)):
        if item == "index.html" or item.startswith("."):
            continue
        item_path = os.path.join(folder_path, item)
        is_dir = os.path.isdir(item_path)
        st = os.stat(item_path)
        mtime = _FIXED_INDEX_MTIME if deterministic else st.st_mtime
        entries.append(_format_nginx_entry(item, is_dir, st.st_size, mtime))

    html = (
        f"<!DOCTYPE html>\n<html>\n<head>\n    <title>Index of /{rel_title}/</title>\n</head>\n"
        f"<body>\n<h1>Index of /{rel_title}/</h1>\n<hr>\n<pre>\n"
        + "\n".join(entries)
        + "\n</pre>\n<hr>\n</body>\n</html>\n"
    )
    with open(os.path.join(folder_path, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)


def _write_zip_sha256(zip_path: str) -> str:
    with open(zip_path, "rb") as f:
        zip_hash = _sha256_bytes(f.read())
    with open(zip_path + ".sha256", "w", encoding="utf-8") as f:
        f.write(zip_hash + "\n")
    return zip_hash


def _verify_zip_matches_addon(zip_path: str, addon_id: str, version: str) -> bool:
    if not os.path.isfile(zip_path) or os.path.getsize(zip_path) == 0:
        return False
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            xml_bytes = zf.read(f"{addon_id}/addon.xml")
        root = ET.fromstring(xml_bytes)
        return root.get("id") == addon_id and root.get("version") == version
    except Exception:
        return False


def _try_reuse_existing_zip(src_zip: str, addon_id: str, version: str, dest_zip: str) -> bool:
    if not _verify_zip_matches_addon(src_zip, addon_id, version):
        return False
    os.makedirs(os.path.dirname(dest_zip), exist_ok=True)
    shutil.copy2(src_zip, dest_zip)
    sha_src = src_zip + ".sha256"
    if os.path.isfile(sha_src):
        with open(sha_src, "r", encoding="utf-8") as f:
            expected = f.read().strip()
        with open(dest_zip, "rb") as f:
            actual = _sha256_bytes(f.read())
        if expected == actual:
            shutil.copy2(sha_src, dest_zip + ".sha256")
            return True
    _write_zip_sha256(dest_zip)
    return True


def _try_download_gh_release_zip(addon_id: str, version: str, dest_zip: str) -> bool:
    repo_name = "repository.kanso" if addon_id == "repository.kanso" else addon_id
    tag = f"v{version}"
    url = f"https://github.com/{_GH_ORG}/{repo_name}/releases/download/{tag}/{addon_id}-{version}.zip"
    headers = {"User-Agent": "Kanso-Repo-Generator/2.0"}
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
    if token:
        headers["Authorization"] = f"Bearer {token}"
    os.makedirs(os.path.dirname(dest_zip), exist_ok=True)
    tmp_zip = dest_zip + ".download.tmp"
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=30) as resp:
            if getattr(resp, "status", 200) != 200:
                return False
            data = resp.read()
        with open(tmp_zip, "wb") as f:
            f.write(data)
        if not _verify_zip_matches_addon(tmp_zip, addon_id, version):
            os.remove(tmp_zip)
            return False
        os.replace(tmp_zip, dest_zip)
        _write_zip_sha256(dest_zip)
        return True
    except (urllib.error.URLError, OSError, TimeoutError, ValueError):
        if os.path.isfile(tmp_zip):
            try:
                os.remove(tmp_zip)
            except OSError:
                pass
        return False


def _package_addon_zip(src_dir: str, addon_id: str, zip_path: str, optimize_pngs: bool = False) -> None:
    os.makedirs(os.path.dirname(zip_path), exist_ok=True)
    if optimize_pngs and shutil.which("oxipng"):
        pngs = []
        for root, dirs, files in os.walk(src_dir):
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith(".")]
            for fn in files:
                if fn.lower().endswith(".png"):
                    pngs.append(os.path.join(root, fn))
        if pngs:
            subprocess.run(["oxipng", "-o", "4", "--strip", "safe", *pngs], check=False)

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(src_dir):
            dirs[:] = sorted(d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith("."))
            for fn in sorted(files):
                if fn in EXCLUDE_FILES or fn.startswith(".") or fn.endswith((".pyc", ".pyo")):
                    continue
                full_path = os.path.join(root, fn)
                rel_path = os.path.relpath(full_path, src_dir)
                arcname = os.path.join(addon_id, rel_path).replace(os.sep, "/")
                zinfo = zipfile.ZipInfo(filename=arcname, date_time=_FIXED_ZIP_DT)
                zinfo.compress_type = zipfile.ZIP_DEFLATED
                zinfo.external_attr = 0o644 << 16
                with open(full_path, "rb") as fh:
                    zf.writestr(zinfo, fh.read())

    _write_zip_sha256(zip_path)


def _copy_addon_metadata(src_dir: str, addon_root: ET.Element, dest_dir: str) -> None:
    os.makedirs(dest_dir, exist_ok=True)
    files_to_copy = ["addon.xml", "changelog.txt", "news.txt"]
    meta_ext = addon_root.find("extension[@point='xbmc.addon.metadata']")
    if meta_ext is None:
        meta_ext = addon_root.find("extension[@point='kodi.addon.metadata']")
    if meta_ext is not None:
        assets = meta_ext.find("assets")
        if assets is not None:
            for art in assets:
                if art.text and art.text.strip():
                    files_to_copy.append(os.path.normpath(art.text.strip()))

    for rel in dict.fromkeys(files_to_copy):
        src = os.path.join(src_dir, rel)
        if not os.path.isfile(src):
            continue
        dst = os.path.join(dest_dir, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)


def _extract_addon_meta(addon_root: ET.Element, fallback_id: str, channel: str) -> dict:
    addon_id = addon_root.get("id", fallback_id)
    addon_name = addon_root.get("name", addon_id)
    addon_version = addon_root.get("version", "1.0.0")
    addon_provider = addon_root.get("provider-name", "Kanso Project")
    summary = ""
    meta_elem = addon_root.find("extension[@point='xbmc.addon.metadata']")
    if meta_elem is None:
        meta_elem = addon_root.find("extension[@point='kodi.addon.metadata']")
    if meta_elem is not None:
        s_elem = meta_elem.find("summary")
        if s_elem is not None and s_elem.text:
            summary = s_elem.text.strip()
        else:
            d_elem = meta_elem.find("description")
            if d_elem is not None and d_elem.text:
                summary = d_elem.text.strip()
    return {
        "channel": channel,
        "id": addon_id,
        "name": addon_name,
        "version": addon_version,
        "provider": addon_provider,
        "summary": summary,
    }


def _build_root_index(output_root: str, channel_addons: dict[str, list[dict]], repo_zip_name: str) -> None:
    autoindex_entries = []
    for fn in sorted(os.listdir(output_root)):
        if fn.endswith((".zip", ".sha256")):
            st = os.stat(os.path.join(output_root, fn))
            autoindex_entries.append(_format_nginx_entry(fn, False, st.st_size, _FIXED_INDEX_MTIME))
    for ch in CHANNELS:
        ch_dir = os.path.join(output_root, ch)
        if os.path.isdir(ch_dir):
            st = os.stat(ch_dir)
            autoindex_entries.append(_format_nginx_entry(ch, True, st.st_size, _FIXED_INDEX_MTIME))

    sections_html = []
    for ch in CHANNELS:
        items = channel_addons.get(ch, [])
        if not items:
            continue
        rows = []
        for meta in sorted(items, key=lambda x: x["name"].lower()):
            rows.append(
                f'                    <tr>\n'
                f'                        <td><strong>{meta["name"]}</strong><br>'
                f'<small style="color:#8b949e;">{meta["id"]}</small></td>\n'
                f'                        <td>{meta["provider"]}</td>\n'
                f'                        <td><span class="badge">v{meta["version"]}</span></td>\n'
                f'                        <td>{meta["summary"]}</td>\n'
                f'                        <td><a href="{ch}/zips/{meta["id"]}/" class="btn btn-sm">Browse</a></td>\n'
                f'                    </tr>'
            )
        sections_html.append(
            f'        <div class="card">\n'
            f'            <h2>{CHANNEL_TITLES[ch]} &mdash; <code>/{ch}/zips/</code></h2>\n'
            f'            <table>\n'
            f'                <thead>\n'
            f'                    <tr><th>Add-on</th><th>Provider</th><th>Version</th><th>Summary</th><th>Folder</th></tr>\n'
            f'                </thead>\n'
            f'                <tbody>\n'
            + "\n".join(rows)
            + '\n                </tbody>\n'
            '            </table>\n'
            '        </div>'
        )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Kanso-Project Kodi Add-on Repository</title>
    <link rel="icon" type="image/png" href="icon.png">
    <style>
        :root {{
            --bg: #0d1117;
            --surface: #161b22;
            --border: #30363d;
            --text: #c9d1d9;
            --heading: #f0f6fc;
            --accent: #58a6ff;
            --accent-hover: #1f6feb;
            --badge: #238636;
            --code-bg: #090d13;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            background-color: var(--bg);
            color: var(--text);
            margin: 0;
            padding: 2rem 1rem;
            display: flex;
            justify-content: center;
        }}
        .container {{ max-width: 960px; width: 100%; }}
        header {{ border-bottom: 1px solid var(--border); padding-bottom: 1.5rem; margin-bottom: 2rem; }}
        h1 {{ color: var(--heading); font-size: 2rem; margin: 0 0 0.5rem 0; }}
        p.subtitle {{ margin: 0; color: #8b949e; font-size: 1.05rem; }}
        .card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 8px; padding: 1.5rem; margin-bottom: 1.5rem; }}
        .card h2 {{ margin-top: 0; color: var(--heading); font-size: 1.25rem; }}
        .install-box {{
            background: var(--code-bg); border: 1px solid var(--border); border-radius: 6px;
            padding: 1rem; font-family: ui-monospace, monospace; margin: 1rem 0; color: #79c0ff;
        }}
        .btn {{
            background: var(--accent); color: #ffffff; padding: 0.6rem 1.2rem; border-radius: 6px;
            text-decoration: none; font-weight: 600; display: inline-block;
        }}
        .btn:hover {{ background: var(--accent-hover); }}
        .btn-sm {{ padding: 0.35rem 0.75rem; font-size: 0.85rem; }}
        pre.autoindex {{
            background: var(--code-bg); border: 1px solid var(--border); border-radius: 6px;
            padding: 1.2rem; font-family: ui-monospace, monospace; font-size: 0.9rem; overflow-x: auto; line-height: 1.5;
        }}
        pre.autoindex a {{ color: var(--accent); text-decoration: none; }}
        pre.autoindex a:hover {{ text-decoration: underline; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 1rem; }}
        th, td {{ text-align: left; padding: 0.75rem; border-bottom: 1px solid var(--border); }}
        th {{ color: var(--heading); font-weight: 600; }}
        .badge {{ background: var(--badge); color: #fff; padding: 0.2rem 0.5rem; border-radius: 12px; font-size: 0.75rem; font-weight: 600; }}
        footer {{ margin-top: 3rem; text-align: center; font-size: 0.85rem; color: #8b949e; border-top: 1px solid var(--border); padding-top: 1.5rem; }}
        footer a {{ color: var(--accent); text-decoration: none; }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <div style="display: flex; align-items: center; gap: 1.25rem;">
                <img src="logo.png" alt="Kanso-Project Logo" style="height: 64px; object-fit: contain;">
                <div>
                    <h1>Kanso-Project Kodi Repository</h1>
                    <p class="subtitle">Multi-version GitHub Pages repository for Kodi 21 (Omega) &amp; Kodi 22 (Piers).</p>
                </div>
            </div>
        </header>

        <div class="card">
            <h2>How to Install in Kodi</h2>
            <ol>
                <li>In Kodi, open <strong>Settings</strong> &rarr; <strong>File Manager</strong> &rarr; <strong>Add source</strong>.</li>
                <li>Enter this exact URL and name it <strong>kanso</strong>:</li>
            </ol>
            <div class="install-box">https://kanso-project.github.io/</div>
            <ol start="3">
                <li>Return to <strong>Settings</strong> &rarr; <strong>Add-ons</strong> &rarr; <strong>Install from zip file</strong> &rarr; <strong>kanso</strong> &rarr; <strong>{repo_zip_name}</strong>.</li>
                <li>Select <strong>Install from repository</strong> &rarr; <strong>Kanso Project Repository</strong>.</li>
            </ol>
            <a href="{repo_zip_name}" class="btn">Download Installer ({repo_zip_name})</a>
        </div>

        <div class="card">
            <h2>Kodi File Manager Index</h2>
            <pre class="autoindex">
{chr(10).join(autoindex_entries)}
            </pre>
        </div>

{chr(10).join(sections_html)}

        <footer>
            <p>Hosted on GitHub Pages &bull; <a href="https://github.com/Kanso-Project">github.com/Kanso-Project</a></p>
        </footer>
    </div>
</body>
</html>
"""
    with open(os.path.join(output_root, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)


def generate_repository(
    source_root: str,
    output_root: str,
    optimize_pngs: bool = False,
    previous_dir: str | None = None,
    release_zips_dir: str | None = None,
    prefer_gh_release: bool = False,
) -> dict[str, list[dict]]:
    os.makedirs(output_root, exist_ok=True)
    open(os.path.join(output_root, ".nojekyll"), "w", encoding="utf-8").close()

    channel_addons: dict[str, list[dict]] = {}
    repo_zip_name = "repository.kanso-2.0.0.zip"

    for ch in CHANNELS:
        ch_src = os.path.join(source_root, ch)
        if not os.path.isdir(ch_src):
            continue

        ch_out = os.path.join(output_root, ch)
        zips_out = os.path.join(ch_out, "zips")
        os.makedirs(zips_out, exist_ok=True)

        addons_root = ET.Element("addons")
        metas: list[dict] = []
        counts = {"reused": 0, "release_dir": 0, "gh_release": 0, "zipped": 0}

        for entry in sorted(os.listdir(ch_src)):
            if entry == "zips" or entry.startswith("."):
                continue
            addon_dir = os.path.join(ch_src, entry)
            xml_path = os.path.join(addon_dir, "addon.xml")
            if not os.path.isdir(addon_dir) or not os.path.isfile(xml_path):
                continue

            addon_root = ET.parse(xml_path).getroot()
            addon_id = addon_root.get("id", entry)
            version = addon_root.get("version", "1.0.0")
            addons_root.append(addon_root)
            metas.append(_extract_addon_meta(addon_root, entry, ch))

            dest_addon_dir = os.path.join(zips_out, addon_id)
            zip_filename = f"{addon_id}-{version}.zip"
            zip_path = os.path.join(dest_addon_dir, zip_filename)

            assembled = False
            if release_zips_dir:
                cand = os.path.join(release_zips_dir, zip_filename)
                if _try_reuse_existing_zip(cand, addon_id, version, zip_path):
                    counts["release_dir"] += 1
                    assembled = True
            if not assembled and previous_dir:
                prev_zip = os.path.join(previous_dir, ch, "zips", addon_id, zip_filename)
                if _try_reuse_existing_zip(prev_zip, addon_id, version, zip_path):
                    counts["reused"] += 1
                    assembled = True
            if not assembled and prefer_gh_release:
                if _try_download_gh_release_zip(addon_id, version, zip_path):
                    counts["gh_release"] += 1
                    assembled = True
            if not assembled:
                _package_addon_zip(addon_dir, addon_id, zip_path, optimize_pngs=optimize_pngs)
                counts["zipped"] += 1

            _copy_addon_metadata(addon_dir, addon_root, dest_addon_dir)
            _write_dir_index(dest_addon_dir, f"{ch}/zips/{addon_id}")

            if addon_id == "repository.kanso":
                repo_zip_name = zip_filename
                shutil.copy2(zip_path, os.path.join(output_root, zip_filename))
                shutil.copy2(zip_path + ".sha256", os.path.join(output_root, zip_filename + ".sha256"))
                for asset in ("icon.png", "logo.png"):
                    ap = os.path.join(addon_dir, asset)
                    if os.path.isfile(ap):
                        shutil.copy2(ap, os.path.join(output_root, asset))

        addons_root[:] = sorted(addons_root, key=lambda el: el.get("id", ""))
        tree = ET.ElementTree(addons_root)
        ET.indent(tree, space="    ")

        addons_xml_path = os.path.join(zips_out, "addons.xml")
        tree.write(addons_xml_path, encoding="utf-8", xml_declaration=True)
        with open(addons_xml_path, "rb") as f:
            raw_xml = f.read()

        gz_bytes = gzip.compress(raw_xml, mtime=0)
        addons_gz_path = os.path.join(zips_out, "addons.xml.gz")
        with open(addons_gz_path, "wb") as f:
            f.write(gz_bytes)
        with open(addons_gz_path + ".sha256", "w", encoding="utf-8") as f:
            f.write(_sha256_bytes(gz_bytes) + "\n")
        with open(os.path.join(zips_out, "addons.xml.md5"), "w", encoding="utf-8") as f:
            f.write(_md5_bytes(raw_xml) + "\n")

        _write_dir_index(zips_out, f"{ch}/zips")
        _write_dir_index(ch_out, ch)
        channel_addons[ch] = metas
        print(
            f"[{ch}] Generated {len(metas)} add-on(s) "
            f"(reused={counts['reused']}, gh_release={counts['gh_release']}, "
            f"release_dir={counts['release_dir']}, zipped={counts['zipped']}), "
            f"sha256={_sha256_bytes(gz_bytes)[:12]}..."
        )

    _build_root_index(output_root, channel_addons, repo_zip_name)
    return channel_addons


def verify_output(output_root: str) -> None:
    for ch in CHANNELS:
        zips_dir = os.path.join(output_root, ch, "zips")
        gz_path = os.path.join(zips_dir, "addons.xml.gz")
        sha_path = gz_path + ".sha256"
        if not os.path.isfile(gz_path) or not os.path.isfile(sha_path):
            raise RuntimeError(f"Missing {gz_path} or {sha_path}")
        with open(gz_path, "rb") as f:
            raw_gz = f.read()
        with open(sha_path, "r", encoding="utf-8") as f:
            expected_sha = f.read().strip()
        if _sha256_bytes(raw_gz) != expected_sha:
            raise RuntimeError(f"Checksum mismatch on {gz_path}")
        root = ET.fromstring(gzip.decompress(raw_gz))
        for addon_el in root.findall("addon"):
            aid = addon_el.get("id")
            ver = addon_el.get("version")
            zpath = os.path.join(zips_dir, aid, f"{aid}-{ver}.zip")
            if not os.path.isfile(zpath) or not os.path.isfile(zpath + ".sha256"):
                raise RuntimeError(f"Missing ZIP or .sha256 for {ch}/{aid}-{ver}")
    print("[OK] All channel manifests, gzip archives, ZIPs, and SHA-256 checksums verified.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Kanso multi-channel Kodi repository.")
    parser.add_argument("--source-dir", default=os.path.dirname(os.path.abspath(__file__)))
    parser.add_argument("--output-dir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "dist_pages"))
    parser.add_argument("--previous-dir", default=None, help="Existing Pages tree to reuse unchanged addon ZIPs from.")
    parser.add_argument("--release-zips-dir", default=None, help="Directory of pre-built release ZIPs to adopt directly.")
    parser.add_argument("--prefer-gh-release", action="store_true", help="Download newly released addon ZIPs from GitHub Releases before falling back to local zipping.")
    parser.add_argument("--optimize-pngs", action="store_true")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()

    if args.verify_only:
        verify_output(args.output_dir)
        return 0

    generate_repository(
        args.source_dir,
        args.output_dir,
        optimize_pngs=args.optimize_pngs,
        previous_dir=args.previous_dir,
        release_zips_dir=args.release_zips_dir,
        prefer_gh_release=args.prefer_gh_release,
    )
    verify_output(args.output_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
