import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import expanded


class ContinuationDraftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        project = ROOT / 'localization'
        cls.draft = json.loads((project / 'drafts/seen2718-0125-0166.json').read_text())
        cls.news = json.loads((project / 'drafts/seen2718-0167-0217.json').read_text())
        cls.rows = cls.draft['messages'] + cls.news['messages']
        cls.opening = json.loads((project / 'drafts/seen2718-0000-0124.json').read_text())
        cls.source = json.loads((project / 'messages/seen2718.psb.json').read_text())
        cls.technical = json.loads((project / 'technical/seen2718.psb.json').read_text())

    def test_source_identity_and_contiguous_nonoverlapping_ids(self):
        for draft in (self.draft, self.news):
            self.assertEqual(draft['format'], 1)
            self.assertEqual(draft['script'], self.source['script'])
            self.assertEqual(draft['source_sha256'], self.technical['source_sha256'])
        rows = self.rows
        self.assertEqual([row['id'] for row in rows],
                         [f'seen2718:{i}' for i in range(125, 218)])
        self.assertEqual(self.draft['messages'][-1]['id'], 'seen2718:166')
        self.assertEqual(self.news['messages'][0]['id'], 'seen2718:167')
        opening_ids = {row['id'] for row in self.opening['messages']}
        source = {row['id']: row for row in self.source['messages']}
        for row in rows:
            with self.subTest(id=row['id']):
                self.assertNotIn(row['id'], opening_ids)
                self.assertEqual(row['original'], source[row['id']]['original'])
                self.assertEqual(row['speaker_original'], source[row['id']]['speaker_original'])

    def test_display_text_fits_font4_without_added_pages(self):
        for row in self.rows:
            with self.subTest(id=row['id']):
                for field in ('translation', 'display_translation'):
                    if field in row:
                        self.assertTrue(row[field].strip())
                        self.assertTrue(all(32 <= ord(char) <= 126 for char in row[field]))
                display = row.get('display_translation', row['translation'])
                encoded, pages = expanded.compile_text(row['original'], display)
                self.assertLessEqual(len(encoded), expanded.MAX_STRING_BYTES)
                self.assertEqual(encoded.count(b'[cut]'), row['original'].count('[cut]'))
                self.assertTrue(all(len(page) <= 3 for page in pages))
                self.assertTrue(encoded.startswith(b'[scale=85,85]'))
                self.assertTrue(encoded.endswith(b'[/scale]'))

    def test_caption_keeps_complete_draft_separate(self):
        captions = [row for row in self.draft['messages'] if 'display_translation' in row]
        self.assertEqual([row['id'] for row in captions], ['seen2718:127'])
        row = captions[0]
        self.assertIn('supporting and connecting bones', row['translation'])
        self.assertNotEqual(row['translation'], row['display_translation'])
        with self.assertRaisesRegex(ValueError, 'screen capacity'):
            expanded.compile_text(row['original'], row['translation'])

    def test_news_captions_and_terminology(self):
        captions = [row for row in self.news['messages'] if 'display_translation' in row]
        self.assertEqual([row['id'] for row in captions],
                         [f'seen2718:{i}' for i in (167, 168, 180, 187, 192, 206, 208, 216)])
        for row in captions:
            with self.subTest(id=row['id']):
                self.assertNotEqual(row['translation'], row['display_translation'])
                self.assertGreater(len(row['translation']), len(row['display_translation']))
        rows = {row['id']: row for row in self.news['messages']}
        self.assertEqual(rows['seen2718:178']['translation'],
                         "'Rim of the Pacific Economics Organization'")
        self.assertIn('bird', rows['seen2718:216']['translation'])
        names = json.loads((ROOT / 'localization/names-english.json').read_text())
        self.assertEqual(names[rows['seen2718:167']['speaker_original']], 'TV News')


if __name__ == '__main__':
    unittest.main()
