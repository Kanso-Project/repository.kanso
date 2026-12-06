"""Validation tests for repository.kanso manifest and assets."""

import os
import unittest
import xml.etree.ElementTree as ET

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))


class TestRepositoryKanso(unittest.TestCase):
    def test_addon_xml_and_github_pages_endpoints(self):
        tree = ET.parse(os.path.join(REPO_ROOT, 'addon.xml'))
        root = tree.getroot()
        self.assertEqual(root.attrib.get('id'), 'repository.kanso')
        self.assertEqual(root.attrib.get('version'), '1.0.0')

        repo_ext = root.find("./extension[@point='xbmc.addon.repository']")
        self.assertIsNotNone(repo_ext)
        info = repo_ext.find('./dir/info')
        checksum = repo_ext.find('./dir/checksum')
        datadir = repo_ext.find('./dir/datadir')
        self.assertEqual(info.text, 'https://kanso-project.github.io/addons.xml')
        self.assertEqual(checksum.text, 'https://kanso-project.github.io/addons.xml.md5')
        self.assertEqual(datadir.text, 'https://kanso-project.github.io/')

    def test_assets_and_news_dividers(self):
        self.assertTrue(os.path.isfile(os.path.join(REPO_ROOT, 'icon.png')))
        self.assertTrue(os.path.isfile(os.path.join(REPO_ROOT, 'logo.png')))
        with open(os.path.join(REPO_ROOT, 'news.txt'), 'r', encoding='utf-8') as f:
            for line in f:
                s = line.strip()
                if s and set(s) <= {'=', '-'}:
                    self.assertLessEqual(len(s), 32)
