"""Evaluate the actual R28 workflow expressions for every supported entry point."""

import unittest
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / '.github/workflows/sapore-private-writer-public-runner.yml'
SIGNAL = 'ops(sapore): process private inbox R28'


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
        self.assertEqual(expected, actual)

    def test_signal_push_needs_enabled_gate(self):
        for enabled in (False, True):
            with self.subTest(enabled=enabled):
                self.check('push', enabled, 'apply' if enabled else None, message=SIGNAL)

    def test_ordinary_push_stays_audit(self):
        for enabled in (False, True):
            with self.subTest(enabled=enabled):
                self.check('push', enabled, 'audit', message='fix: workflow audit')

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


if __name__ == '__main__':
    unittest.main()
