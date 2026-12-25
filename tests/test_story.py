import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from expanded import compile_story_text, TAG
from fill_story import caption
from story import PROJECT, OPENING


class StoryTests(unittest.TestCase):
    def test_automatic_caption_keeps_page_boundaries(self):
        full = 'A long English sentence ' * 12 + '[cut]The end.'
        short = caption('あ[cut]い', full)
        self.assertLess(len(short), len(full))
        self.assertTrue(short.endswith('[cut]The end.'))
        self.assertLessEqual(len(compile_story_text('あ[cut]い', short)[0]), 251)

    def test_drafts_match_sources_and_fit(self):
        ids = set()
        names = json.loads((PROJECT / 'names-full.json').read_text())
        drafts = [PROJECT / 'drafts' / f for f in OPENING] + sorted((PROJECT / 'story').glob('*.psb.json'))
        for path in drafts:
            batch = json.loads(path.read_text())
            data = json.loads((PROJECT / 'messages' / (batch['script'] + '.json')).read_text())
            records = {m['id']: m for m in data['messages']}
            for row in batch['messages']:
                key = row['id']
                self.assertNotIn(key, ids)
                ids.add(key)
                self.assertEqual(row['original'], records[key]['original'])
                self.assertEqual(row['speaker_original'], records[key]['speaker_original'])
                if row['speaker_original']:
                    self.assertIn(row['speaker_original'], names)
                self.assertEqual(TAG.findall(row['original']), TAG.findall(row['translation']))
                self.assertTrue(row['translation'].strip().isascii())
                encoded, _ = compile_story_text(row['original'], row.get('display_translation', row['translation']))
                self.assertLessEqual(len(encoded), 251)
        self.assertTrue({f'seen2718:{i}' for i in range(415)} <= ids)

    def test_centered_page_boundary(self):
        text = '[center]One[/center][cut][enter][center]Two[/center]'
        encoded, pages = compile_story_text(text, text)
        self.assertEqual(pages, [['One'], ['', 'Two']])
        self.assertEqual(encoded.count(b'[center]'), 2)
        self.assertEqual(encoded.count(b'[cut]'), 1)
        self.assertEqual(encoded.count(b'[enter]'), 1)
        self.assertLessEqual(len(encoded), 251)

    def test_special_source_scale_is_not_duplicated(self):
        encoded, _ = compile_story_text('「[scale=85,85]あ[/scale]」',
                                        '[scale=85,85]Hi[/scale]')
        self.assertEqual(encoded.count(b'[scale='), 1)
        encoded, _ = compile_story_text('「あ」\r', 'Hi\r')
        self.assertTrue(encoded.endswith(b'[/scale]\r'))

    def test_reject_tag_loss_and_controls(self):
        for original, text in [('a\r', 'Hi'), ('[center]a[/center]', 'Hi'),
                               ('[enter]a', 'Hi'), ('a', 'Hi\x00'),
                               ('[center]a[/center]', '[center]' + 'a' * 33 + '[/center]')]:
            with self.assertRaises(ValueError):
                compile_story_text(original, text)
