"""Evaluate the actual R28 workflow expressions for every supported entry point."""

import unittest
import os
import subprocess
import tempfile
import textwrap
import json
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / '.github/workflows/sapore-private-writer-public-runner.yml'
SIGNAL = 'ops(sapore): process private inbox R28'
REFRESH_SIGNAL = 'ops(sapore): refresh private capacity R28'
LEGACY_SIGNAL = 'ops(sapore): process legacy maintenance R28'


def expression_after(text, marker):
    lines = text.splitlines()
    index = lines.index(marker)
    indentation = len(marker) - len(marker.lstrip())
    result = []
    for line in lines[index + 1:]:
        if line.strip() and len(line) - len(line.lstrip()) <= indentation:
            break
        result.append(line.strip())
    return ' '.join(result).strip().removeprefix('${{').removesuffix('}}').strip()


def evaluate(expression, context):
    # These checked-in conditions use only &&, ||, comparisons, and literals.
    expression = expression.replace('&&', ' and ').replace('||', ' or ')
    return eval(expression, {'__builtins__': {}}, context)


def observe(mode, enabled):
    text = WORKFLOW.read_text()
    start = text.index("          import datetime, json, os, pathlib")
    end = text.index("          PY", start)
    code = textwrap.dedent(text[start:end])
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        env = dict(os.environ, SAPORE_MODE=mode, SAPORE_R28_ENABLED='true' if enabled else 'false',
            GITHUB_REPOSITORY='enricobertotti-rgb/Ricettario-personale', GITHUB_SHA='a'*40,
            GITHUB_RUN_ID='123', GITHUB_RUN_ATTEMPT='1', RUNNER_ADMISSION_PATH=str(root/'observation'),
            GITHUB_OUTPUT=str(root/'outputs'), GITHUB_STEP_SUMMARY=str(root/'summary'))
        subprocess.run(['python', '-c', code], env=env, check=True, capture_output=True)
        return json.loads((root/'observation').read_text()), (root/'outputs').read_text() == 'execute=true\n'


class WorkflowGates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = WORKFLOW.read_text()
        cls.gate = expression_after(text, '    if: >-')
        cls.mode = expression_after(text, '      SAPORE_MODE: >-')

    def check(self, event, enabled, expected, mode='', message='', qa='', commit='', repository='enricobertotti-rgb/Ricettario-personale', ref='refs/heads/main'):
        context = {
            'github': SimpleNamespace(repository=repository, ref=ref, event_name=event,
                event=SimpleNamespace(head_commit=SimpleNamespace(message=message))),
            'inputs': SimpleNamespace(mode=mode, qa_run_id=qa, public_commit=commit),
            'vars': SimpleNamespace(SAPORE_R28_ENABLED='true' if enabled else 'false'),
        }
        admitted = bool(evaluate(self.gate, context))
        actual = evaluate(self.mode, context) if admitted else None
        if actual and not observe(actual, enabled)[1]:
            actual = None
        self.assertEqual(expected, actual)

    def test_signal_push_needs_enabled_gate(self):
        for enabled in (False, True):
            with self.subTest(enabled=enabled):
                self.check('push', enabled, 'apply' if enabled else None, message=SIGNAL)

    def test_ordinary_push_stays_audit(self):
        for enabled in (False, True):
            with self.subTest(enabled=enabled):
                self.check('push', enabled, 'audit', message='fix: workflow audit')

    def test_capacity_refresh_requires_exact_signal_and_existing_gate(self):
        for enabled in (False, True):
            with self.subTest(enabled=enabled):
                self.check('push', enabled, 'refresh-capacity' if enabled else None,
                           message=REFRESH_SIGNAL)
                self.check('workflow_dispatch', enabled, 'refresh-capacity' if enabled else None,
                           mode='refresh-capacity')
                observation, execute = observe('refresh-capacity', enabled)
                self.assertIs(execute, enabled)
                self.assertIs(observation['writer_admitted'], enabled)
        self.check('push', True, 'audit', message=REFRESH_SIGNAL + ' extra')
        self.check('push', True, None, message=REFRESH_SIGNAL, ref='refs/heads/another')
        self.check('push', True, None, message=REFRESH_SIGNAL, repository='another/repository')

    def test_legacy_maintenance_needs_exact_signal_and_existing_gate(self):
        for enabled in (False, True):
            with self.subTest(enabled=enabled):
                self.check('push', enabled, 'repair-legacy' if enabled else None, message=LEGACY_SIGNAL)
                self.check('workflow_dispatch', enabled, 'repair-legacy' if enabled else None, mode='repair-legacy')
                observation, execute = observe('repair-legacy', enabled)
                self.assertIs(execute, enabled)
                self.assertIs(observation['writer_admitted'], enabled)
        self.check('push', True, 'audit', message=LEGACY_SIGNAL + ' extra')
        self.check('push', True, None, message=LEGACY_SIGNAL, ref='refs/heads/another')
        self.check('push', True, None, message=LEGACY_SIGNAL, repository='another/repository')

    def test_manual_modes_and_schedule(self):
        for enabled in (False, True):
            with self.subTest(enabled=enabled):
                self.check('workflow_dispatch', enabled, 'audit', mode='audit')
                self.check('workflow_dispatch', enabled, 'apply' if enabled else None, mode='apply')
                self.check('workflow_dispatch', enabled, 'finalize' if enabled else None,
                           mode='finalize', qa='1234', commit='a' * 40)
                self.check('schedule', enabled, 'apply' if enabled else None)

    def test_finalize_requires_both_evidence_inputs(self):
        for qa, commit in (('', ''), ('1234', ''), ('', 'a' * 40)):
            with self.subTest(qa=qa, commit=commit):
                self.check('workflow_dispatch', True, None, mode='finalize', qa=qa, commit=commit)

    def test_repository_and_branch_guards_remain(self):
        self.check('push', True, None, message=SIGNAL, repository='another/repository')
        self.check('push', True, None, message=SIGNAL, ref='refs/heads/another')

    def test_status_observes_closed_gate_without_private_execution(self):
        for enabled in (False, True):
            observation, execute = observe('status', enabled)
            self.assertFalse(execute)
            self.assertIs(observation['gate_enabled'], enabled)
            self.assertFalse(observation['writer_admitted'])
            self.assertEqual(set(observation), {'schema', 'repository', 'workflow',
                'public_commit', 'run_id', 'run_attempt', 'observed_at', 'mode',
                'gate_enabled', 'writer_admitted'})

    def test_secrets_and_execution_are_guarded_by_actual_observation(self):
        text = WORKFLOW.read_text()
        for name in ('Require existing private secret', 'Checkout only private canonical repository',
                     'Execute consolidated runner under the R28 lock'):
            step = text.split('      - name: ' + name + '\n', 1)[1].split('      - ', 1)[0]
            self.assertIn("if: steps.admission.outputs.execute == 'true'", step)
        self.assertIn('python -m tools.sapore_runner --mode "$SAPORE_MODE"', text)
        for obsolete in ('git reset --hard', 'python tools/r14_inbox.py', 'python -m tools.r30_pipeline'):
            self.assertNotIn(obsolete, text)


if __name__ == '__main__':
    unittest.main()
