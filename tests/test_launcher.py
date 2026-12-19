from contextlib import redirect_stderr
import importlib.util
import io
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('launcher', Path(__file__).parents[1] / 'patch.py')
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)


class LauncherTests(unittest.TestCase):
    def test_legacy_check_unchanged(self):
        with patch.object(launcher, 'localize_main') as call:
            launcher.main(['check', '--iso', 'source.iso', '--project', 'my-project'])
        self.assertEqual(call.call_args.args[0], ['check', 'source.iso', 'my-project'])

    def test_deprecated_flag_forwarded_for_compiler_rejection(self):
        with patch.object(launcher, 'expanded_main') as call:
            launcher.main(['expanded-preview', 'seen2718:12', '--paginate'])
        forwarded = call.call_args.args[0]
        self.assertEqual(forwarded[0], 'preview')
        self.assertIn('--paginate', forwarded)
        self.assertEqual(forwarded[forwarded.index('--message') + 1], 'seen2718:12')

    def test_pagination_never_silently_enabled(self):
        with patch.object(launcher, 'expanded_main') as call:
            launcher.main(['expanded-check'])
        self.assertNotIn('--paginate', call.call_args.args[0])

    def test_explicit_drafts_replace_default_batch(self):
        with patch.object(launcher, 'expanded_main') as call:
            launcher.main(['expanded-check', '--draft', 'one.json', '--draft', 'two.json'])
        forwarded = call.call_args.args[0]
        self.assertEqual([forwarded[i + 1] for i, item in enumerate(forwarded) if item == '--draft'],
                         ['one.json', 'two.json'])

    def test_expanded_build_custom_output(self):
        with patch.object(launcher, 'expanded_main') as call:
            launcher.main(['expanded-build', '--paginate', '--output', 'new.iso'])
        forwarded = call.call_args.args[0]
        self.assertEqual(forwarded[forwarded.index('--output') + 1], 'new.iso')

    def test_expanded_flags_rejected_by_legacy_mode(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            launcher.main(['build', '--paginate'])


if __name__ == '__main__':
    unittest.main()
