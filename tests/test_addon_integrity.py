"""Validation tests for repository.kanso multi-channel manifest, submodules, and generator."""

import configparser
import gzip
import hashlib
import os
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET

import _repo_generator

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
ADDON_DIR = os.path.join(REPO_ROOT, 'repo', 'repository.kanso')


def _parse_ver_tuple(ver: str) -> tuple[int, ...]:
    return tuple(int(p) for p in ver.split('+', 1)[0].split('.'))


def _matching_channels(addon_xml_path: str, kodi_api_ver: str) -> list[str]:
    root = ET.parse(addon_xml_path).getroot()
    repo_ext = root.find("./extension[@point='xbmc.addon.repository']")
    ver = _parse_ver_tuple(kodi_api_ver)
    matched = []
    for d in repo_ext.findall('./dir'):
        minv = d.get('minversion')
        maxv = d.get('maxversion')
        if minv and ver < _parse_ver_tuple(minv):
            continue
        if maxv and ver > _parse_ver_tuple(maxv):
            continue
        info = d.find('info').text
        m = re.search(r'/(repo|omega|piers)/zips/', info)
        if m:
            matched.append(m.group(1))
    return matched


class TestRepositoryKanso(unittest.TestCase):
    def test_addon_xml_multi_channel_endpoints_and_bounds(self):
        xml_path = os.path.join(ADDON_DIR, 'addon.xml')
        tree = ET.parse(xml_path)
        root = tree.getroot()
        self.assertEqual(root.attrib.get('id'), 'repository.kanso')
        self.assertEqual(root.attrib.get('version'), '2.0.0')

        repo_ext = root.find("./extension[@point='xbmc.addon.repository']")
        self.assertIsNotNone(repo_ext)
        dirs = repo_ext.findall('./dir')
        self.assertEqual(len(dirs), 3)

        for d in dirs:
            info = d.find('info').text
            checksum = d.find('checksum')
            hashes = d.find('hashes')
            self.assertTrue(info.endswith('/addons.xml.gz'))
            self.assertEqual(checksum.get('verify'), 'sha256')
            self.assertEqual(checksum.text, info + '.sha256')
            self.assertEqual(hashes.text, 'sha256')

        self.assertEqual(_matching_channels(xml_path, '21.3.0'), ['repo', 'omega'])
        self.assertEqual(_matching_channels(xml_path, '21.90.701'), ['repo', 'piers'])
        self.assertEqual(_matching_channels(xml_path, '22.0.0'), ['repo', 'piers'])

    def test_gitmodules_channel_matrix(self):
        cfg = configparser.ConfigParser()
        cfg.read(os.path.join(REPO_ROOT, '.gitmodules'), encoding='utf-8')
        paths = {cfg[s]['path'] for s in cfg.sections()}
        expected = {
            'repo/resource.images.studios.kanso.coloured',
            'repo/resource.images.studios.kanso.white',
            'omega/plugin.video.kanso',
            'omega/service.kanso',
            'omega/context.kanso',
            'omega/service.subtitles.kanso',
            'omega/metadata.anime.kanso',
            'omega/service.kanso.gatecrasher',
            'omega/service.kanso.megacloud',
            'omega/service.scraper.kanso',
            'omega/plugin.autowidget.kanso',
            'piers/plugin.video.kanso',
            'piers/service.kanso',
            'piers/context.kanso',
            'piers/service.subtitles.kanso',
            'piers/metadata.anime.kanso',
            'piers/service.kanso.gatecrasher',
            'piers/service.kanso.megacloud',
            'piers/service.scraper.kanso',
            'piers/plugin.autowidget.kanso',
        }
        self.assertEqual(paths, expected)

    def test_assets_and_news_dividers(self):
        self.assertTrue(os.path.isfile(os.path.join(ADDON_DIR, 'icon.png')))
        self.assertTrue(os.path.isfile(os.path.join(ADDON_DIR, 'logo.png')))
        with open(os.path.join(ADDON_DIR, 'news.txt'), 'r', encoding='utf-8') as f:
            for line in f:
                s = line.strip()
                if s and set(s) <= {'=', '-'}:
                    self.assertLessEqual(len(s), 32)

    def test_repo_generator_produces_verified_channels(self):
        with tempfile.TemporaryDirectory() as tmp:
            channels = _repo_generator.generate_repository(REPO_ROOT, tmp, optimize_pngs=False)
            _repo_generator.verify_output(tmp)
            self.assertEqual(len(channels['repo']), 3)
            self.assertEqual(len(channels['omega']), 9)
            self.assertEqual(len(channels['piers']), 8)

            with open(os.path.join(tmp, 'omega', 'zips', 'addons.xml.gz'), 'rb') as f:
                gz = f.read()
            with open(os.path.join(tmp, 'omega', 'zips', 'addons.xml.gz.sha256'), 'r', encoding='utf-8') as f:
                sha = f.read().strip()
            self.assertEqual(hashlib.sha256(gz).hexdigest(), sha)
            omega_ids = {el.get('id') for el in ET.fromstring(gzip.decompress(gz)).findall('addon')}
            self.assertIn('plugin.video.kanso', omega_ids)
            self.assertIn('metadata.anime.kanso', omega_ids)

    def test_deterministic_zip_and_incremental_previous_dir_reuse(self):
        import zipfile

        with tempfile.TemporaryDirectory() as src_tmp, \
             tempfile.TemporaryDirectory() as out1, \
             tempfile.TemporaryDirectory() as out2, \
             tempfile.TemporaryDirectory() as rel_dir:
            addon_dir = os.path.join(src_tmp, 'omega', 'plugin.test.demo')
            os.makedirs(addon_dir, exist_ok=True)
            addon_xml = (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<addon id="plugin.test.demo" name="Demo" version="1.0.0.omega.1" provider-name="Kanso">\n'
                '  <extension point="xbmc.addon.metadata"><summary>Demo</summary></extension>\n'
                '</addon>\n'
            )
            with open(os.path.join(addon_dir, 'addon.xml'), 'w', encoding='utf-8') as f:
                f.write(addon_xml)
            with open(os.path.join(addon_dir, 'main.py'), 'w', encoding='utf-8') as f:
                f.write('print("hello")\n')

            # Two independent runs produce byte-identical ZIPs and SHA-256 checksums
            _repo_generator.generate_repository(src_tmp, out1, optimize_pngs=False)
            _repo_generator.generate_repository(src_tmp, out2, optimize_pngs=False)
            z1 = os.path.join(out1, 'omega', 'zips', 'plugin.test.demo', 'plugin.test.demo-1.0.0.omega.1.zip')
            z2 = os.path.join(out2, 'omega', 'zips', 'plugin.test.demo', 'plugin.test.demo-1.0.0.omega.1.zip')
            with open(z1, 'rb') as f1, open(z2, 'rb') as f2:
                self.assertEqual(f1.read(), f2.read())
            with open(z1 + '.sha256', 'r', encoding='utf-8') as s1, open(z2 + '.sha256', 'r', encoding='utf-8') as s2:
                self.assertEqual(s1.read(), s2.read())

            # Incremental reuse from previous_dir adopts pre-existing ZIP verbatim
            marker_zip = os.path.join(rel_dir, 'plugin.test.demo-1.0.0.omega.1.zip')
            with zipfile.ZipFile(marker_zip, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr('plugin.test.demo/addon.xml', addon_xml)
                zf.writestr('plugin.test.demo/marker.txt', 'from-release-dir')
            with tempfile.TemporaryDirectory() as out3:
                _repo_generator.generate_repository(src_tmp, out3, release_zips_dir=rel_dir)
                z3 = os.path.join(out3, 'omega', 'zips', 'plugin.test.demo', 'plugin.test.demo-1.0.0.omega.1.zip')
                with zipfile.ZipFile(z3, 'r') as zf:
                    self.assertIn('plugin.test.demo/marker.txt', zf.namelist())

                # Reusing out3 as previous_dir preserves marker.txt without re-zipping
                with tempfile.TemporaryDirectory() as out4:
                    _repo_generator.generate_repository(src_tmp, out4, previous_dir=out3)
                    z4 = os.path.join(out4, 'omega', 'zips', 'plugin.test.demo', 'plugin.test.demo-1.0.0.omega.1.zip')
                    with zipfile.ZipFile(z4, 'r') as zf:
                        self.assertIn('plugin.test.demo/marker.txt', zf.namelist())

