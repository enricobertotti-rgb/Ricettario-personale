"""Exercise the production audit-only Bash with disposable command stubs."""
import os
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / '.github/workflows/sapore-private-writer-public-runner.yml'
SUITES = ('r13', 'r14', 'r15', 'r18', 'r21', 'r22', 'r26', 'r30',
          'spec26', 'transport', 'photo_index')


class AuditSuiteTests(unittest.TestCase):
    def run_audit(self, mode, failing=''):
        text = WORKFLOW.read_text()
        start = text.index('          if [[ "$SAPORE_MODE" == "audit" ]]; then')
        end = text.index('          echo "Private baseline validated', start)
        script = 'set -euo pipefail\n' + textwrap.dedent(text[start:end])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binary = root / 'python'
            binary.write_text('''#!/bin/sh
printf '%s\\n' "$*" >> "$CALLS"
if [ "$5" = "tests/$FAILING_SUITE" ]; then
  echo 'PRIVATE_SENTINEL'
  exit 1
fi
''')
            binary.chmod(0o755)
            env = dict(os.environ, PATH=directory + os.pathsep + os.environ['PATH'],
                       CALLS=str(root / 'calls'), LOG=str(root / 'log'),
                       SAPORE_MODE=mode, FAILING_SUITE=failing)
            result = subprocess.run(['bash', '-c', script], env=env,
                                    capture_output=True, text=True)
            calls = (root / 'calls').read_text().splitlines() if (root / 'calls').exists() else []
            return result, calls

    def test_audit_runs_every_production_suite(self):
        result, calls = self.run_audit('audit')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(calls, ['-m unittest discover -s tests/' + suite + " -p test_*.py"
                                 for suite in SUITES])

    def test_apply_and_finalize_do_not_repeat_regressions(self):
        for mode in ('apply', 'finalize'):
            with self.subTest(mode=mode):
                result, calls = self.run_audit(mode)
                self.assertEqual(result.returncode, 0)
                self.assertEqual(calls, [])

    def test_specialist_regression_stops_audit_without_private_output(self):
        result, calls = self.run_audit('audit', failing='spec26')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('suite spec26 failed', result.stdout)
        self.assertNotIn('PRIVATE_SENTINEL', result.stdout + result.stderr)
        self.assertEqual(len(calls), 9)


if __name__ == '__main__':
    unittest.main()
