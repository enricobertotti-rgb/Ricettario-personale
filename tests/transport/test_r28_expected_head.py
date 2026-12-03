"""Run the actual pre-writer Bash against disposable local Git repositories."""
import os
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / '.github/workflows/sapore-private-writer-public-runner.yml'


def apply_prefix():
    text = WORKFLOW.read_text()
    step = text.split('      - name: Apply private requests with original R14/R26 writer and CAS\n', 1)[1]
    body = step.split('        run: |\n', 1)[1]
    # Include the production loop, refresh, guard and first actual writer call.
    prefix = body.split('            if ! python tools/audit.py', 1)[0]
    return textwrap.dedent(prefix)


class ExpectedHeadTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.remote = self.root / 'remote.git'
        self.author = self.root / 'author'
        self.writer = self.root / 'writer'
        self.calls = self.root / 'writer-calls'
        self.git('init', '--bare', str(self.remote))
        self.git('init', '-b', 'main', str(self.author))
        self.git('-C', str(self.author), 'config', 'user.email', 'test@example.invalid')
        self.git('-C', str(self.author), 'config', 'user.name', 'Local regression test')
        self.git('-C', str(self.author), 'remote', 'add', 'origin', str(self.remote))
        self.expected = self.advance('initial')
        self.git('clone', '--branch', 'main', str(self.remote), str(self.writer))
        self.assertEqual(self.git('-C', str(self.writer), 'rev-parse', 'HEAD'), self.expected)
        binaries = self.root / 'bin'
        binaries.mkdir()
        python = binaries / 'python'
        python.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$TEST_WRITER_CALLS"\n')
        python.chmod(0o755)
        self.env = dict(os.environ, PATH=str(binaries) + os.pathsep + os.environ['PATH'],
                        RUNNER_TEMP=str(self.root), TEST_WRITER_CALLS=str(self.calls),
                        TEST_AUTHOR=str(self.author), SAPORE_EXPECTED_PRIVATE_HEAD=self.expected)

    def git(self, *args):
        return subprocess.check_output(['git', *args], stderr=subprocess.DEVNULL, text=True).strip()

    def advance(self, value):
        (self.author / 'version').write_text(value + '\n')
        self.git('-C', str(self.author), 'add', 'version')
        self.git('-C', str(self.author), 'commit', '-m', value)
        self.git('-C', str(self.author), 'push', 'origin', 'main')
        return self.git('-C', str(self.author), 'rev-parse', 'HEAD')

    def run_prefix(self, suffix='  break\ndone\n'):
        return subprocess.run(['bash', '-c', apply_prefix() + suffix], cwd=self.writer,
                              env=self.env, capture_output=True, text=True)

    def test_head_advancing_after_preflight_stops_before_writer(self):
        latest = self.advance('after-preflight')
        result = self.run_prefix()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn('Private HEAD differs from supplied expected SHA', result.stdout)
        self.assertFalse(self.calls.exists())
        self.assertEqual(self.git('-C', str(self.writer), 'rev-parse', 'HEAD'), latest)

    def test_matching_head_allows_writer(self):
        result = self.run_prefix()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.calls.read_text().splitlines(), ['tools/r14_inbox.py'])

    def test_unpinned_apply_allows_refreshed_head(self):
        self.advance('unpinned-refresh')
        self.env['SAPORE_EXPECTED_PRIVATE_HEAD'] = ''
        result = self.run_prefix()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.calls.read_text().splitlines(), ['tools/r14_inbox.py'])

    def test_every_retry_rechecks_before_calling_writer(self):
        result = self.run_prefix('''
  if [[ "$attempt" == 1 ]]; then
    printf 'changed-during-retry\\n' > "$TEST_AUTHOR/version"
    git -C "$TEST_AUTHOR" add version
    git -C "$TEST_AUTHOR" commit -qm retry-change
    git -C "$TEST_AUTHOR" push -q origin main
  else
    break
  fi
done
''')
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn('Private HEAD differs from supplied expected SHA', result.stdout)
        self.assertEqual(self.calls.read_text().splitlines(), ['tools/r14_inbox.py'])


if __name__ == '__main__':
    unittest.main()
