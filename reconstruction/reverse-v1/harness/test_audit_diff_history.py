import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from audit_diff_history import main, signals


class HistoryTests(unittest.TestCase):
    def test_nested_failure_not_hidden_by_summary(self):
        d = dict(status='PASS', gates=dict(identity=dict(pass_flag=True),
                 teeth=[dict(status='BUILD_FAIL')], coverage={'pass': None}))
        self.assertEqual(signals(d), ['failed:teeth', 'unmeasured:coverage'])

    def test_no_summary_and_no_identity(self):
        d = dict(result=dict(mismatches=1), gates=dict(custom={'ok': True}))
        self.assertEqual(signals(d), ['no_identity_gate', 'result_mismatch'])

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
