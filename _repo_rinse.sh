#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

KEEP_VERSIONS="${KEEP_VERSIONS:-3}"

git pull --ff-only || true
git clean -xfd -e dist_pages
git submodule foreach --recursive git clean -xfd
git reset --hard
git submodule foreach --recursive git reset --hard
git submodule update --init --recursive

shopt -s nullglob

if [[ -d dist_pages ]]; then
    for zip_root in dist_pages/*/zips; do
        while IFS= read -r -d '' folder; do
            mapfile -d '' -t zips < <(
                find "$folder" -maxdepth 1 -type f -name '*.zip' -printf '%f\0' |
                    LC_ALL=C sort -zVr
            )
            for zip in "${zips[@]:$KEEP_VERSIONS}"; do
                rm -f -- "$folder/$zip" "$folder/$zip.sha256"
            done
        done < <(find "$zip_root" -type d -print0)
    done
fi

echo "[OK] Submodules reset and local staging pruned (keep latest ${KEEP_VERSIONS})."
