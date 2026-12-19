from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from test_localize import make_test_iso
import drafts
import localize


class DraftTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.iso = self.root / 'source.iso'
        self.project = self.root / 'project'
        self.incoming = self.root / 'input.json'
        self.draft = self.root / 'draft.json'
        make_test_iso(self.iso)
        with redirect_stdout(io.StringIO()):
            localize.create_project(self.iso, self.project, [])
        self.messages = self.project / 'messages/seen0001.psb.json'

    def prepare(self, text='Hello world'):
        self.incoming.write_text(json.dumps({'format': 1, 'script': 'seen0001.psb',
                                            'translations': {'seen0001:7': text}}))
        with redirect_stdout(io.StringIO()):
            drafts.create_draft(self.project, self.incoming, self.draft)

    def merge(self, apply=False):
        with redirect_stdout(io.StringIO()):
            return drafts.merge_draft(self.iso, self.project, self.draft, apply)

    def test_draft_contains_original_and_source_identity(self):
        self.prepare()
        document = localize.load_json(self.draft)
        self.assertEqual(document['messages'][0]['original'], 'あ' * 24)
        self.assertEqual(document['messages'][0]['translation'], 'Hello world')
        self.assertEqual(len(document['source_sha256']), 64)

    def test_dry_run_does_not_change_project(self):
        self.prepare()
        before = self.messages.read_bytes()
        report = self.merge()
        self.assertEqual(report['stats']['new_entries_ready_to_merge'], 1)
        self.assertEqual(self.messages.read_bytes(), before)

    def test_merge_only_empty_translation(self):
        self.prepare()
        self.merge(apply=True)
        row = localize.load_json(self.messages)['messages'][0]
        self.assertEqual(row['translation'], 'Hello world')
        self.assertEqual(row['status'], 'draft')
        self.assertTrue(localize.compile_project(self.iso, self.project)[1]['ok'])
        before = self.messages.read_bytes()
        report = self.merge(apply=True)
        self.assertEqual(report['stats']['existing_translations_preserved'], 1)
        self.assertEqual(self.messages.read_bytes(), before)

    def test_preserves_preexisting_user_work(self):
        self.prepare()
        doc = localize.load_json(self.messages)
        doc['messages'][0]['translation'] = 'User work'
        doc['messages'][0]['notes'] = 'Do not change'
        self.messages.write_text(json.dumps(doc))
        before = self.messages.read_bytes()
        self.merge(apply=True)
        self.assertEqual(self.messages.read_bytes(), before)

    def test_long_draft_saved_without_breaking_build(self):
        self.prepare('This translation is much too long for the available fixed-size source slot.')
        before = self.messages.read_bytes()
        report = self.merge(apply=True)
        self.assertEqual(report['stats']['blocked_by_builder'], 1)
        self.assertEqual(self.messages.read_bytes(), before)
        self.assertTrue(localize.compile_project(self.iso, self.project)[1]['ok'])

    def test_source_and_duplicate_ids_rejected(self):
        self.prepare()
        doc = localize.load_json(self.draft)
        doc['messages'].append(doc['messages'][0].copy())
        self.draft.write_text(json.dumps(doc))
        with self.assertRaises(ValueError):
            self.merge(apply=True)
        doc['messages'] = doc['messages'][:1]
        doc['messages'][0]['original'] = 'Changed'
        self.draft.write_text(json.dumps(doc))
        with self.assertRaises(ValueError):
            self.merge(apply=True)


if __name__ == '__main__':
    unittest.main()
