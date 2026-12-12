import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from audit_diff_history import main, signals


class HistoryTests(unittest.TestCase):
    def test_nested_failure_not_hidden_by_summary(self):
        d = dict(status='PASS', gates=dict(identity={'pass': True},
                 teeth=[dict(status='BUILD_FAIL')], coverage={'pass': None}))
        self.assertEqual(signals(d), ['failed:teeth', 'unmeasured:coverage'])

    def test_no_summary_and_no_identity(self):
        d = dict(result=dict(mismatches=1), gates=dict(custom={'ok': True}))
        self.assertEqual(signals(d), ['no_identity_gate', 'result_mismatch'])

    def test_split_identity_requires_all_three(self):
        gates = {k + '_identity': {'pass': True} for k in ('float', 'int', 'string')}
        self.assertEqual(signals(dict(gates=gates)), [])
        gates['int_identity']['pass'] = False
        self.assertIn('failed:int_identity', signals(dict(gates=gates)))
        del gates['string_identity']
        self.assertIn('no_identity_gate', signals(dict(gates=gates)))

    def test_specialized_checks_not_equivalence(self):
        gates = {k: {'pass': True} for k in ('early_returns', 'c_no_call_correct', 'c_calls_correct')}
        self.assertEqual(signals(dict(gates=gates)), ['specialized_only:call_contract'])
        gates['c_calls_correct'] = {}
        self.assertIn('unmeasured:c_calls_correct', signals(dict(gates=gates)))

    def test_lifecycle_not_general_identity(self):
        gates = {k: {'pass': True} for k in ('create_chain', 'c_create', 'c_dispose_owns1',
                                             'c_dispose_owns0', 'c_null', 'c_free_order')}
        self.assertEqual(signals(dict(gates=gates)), ['specialized_only:lifecycle_contract'])
        gates['c_null']['pass'] = False
        self.assertIn('failed:c_null', signals(dict(gates=gates)))

    def test_zero_catches_cannot_pass(self):
        for label in ('caught', 'caught_cases'):
            d = dict(gates=dict(identity={'pass': True}, teeth=[{label: 0, 'status': 'PASS'}]))
            self.assertIn('uncaught:teeth', signals(d))

    def test_duplicate_key_and_strict_exit(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(tmp)
            f = root / 'row.json'
            f.write_text('{"gates":{"identity":{"pass":false,"pass":true}}}')
            self.assertEqual(main(root), 2)
            f.write_text('{"gates":{"identity":{"pass":false}}}')
            self.assertEqual(main(root), 0)
            self.assertEqual(main(root, strict=True), 1)

    def test_empty_and_malformed_inputs(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(tmp)
            self.assertEqual(main(root), 2)
            (root / 'good.json').write_text(json.dumps({'gates': {'identity': {'pass': True}}}))
            self.assertEqual(main(root), 0)
            (root / 'bad.json').write_text('{')
            self.assertEqual(main(root), 2)


if __name__ == '__main__':
    unittest.main()
