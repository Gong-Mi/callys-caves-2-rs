"""Inventory historical gate signals. No execution, no equivalence verdict."""
import json
import sys
from pathlib import Path
from collections import Counter


def signals(d):
    flags = set()
    if d.get('status') == 'FAIL':
        flags.add('reported_failure')
    if d.get('result', {}).get('mismatches'):
        flags.add('result_mismatch')
    gates = d['gates']
    if not isinstance(gates, dict) or not gates:
        raise ValueError('empty or invalid gates')
    if 'identity' not in gates:
        flags.add('no_identity_gate')
    def visit(node, key):
        if isinstance(node, list):
            for item in node:
                visit(item, key)
        elif isinstance(node, dict):
            if (node.get('pass') is False or node.get('ok') is False or
                    node.get('status') in ('FAIL', 'BUILD_FAIL')):
                flags.add('failed:' + key)
            if any(node.get(k, True) is None for k in ('pass', 'ok')):
                flags.add('unmeasured:' + key)
            if node.get('mismatches'):
                flags.add('mismatch:' + key)
            for value in node.values():
                visit(value, key)
    for name, gate in gates.items():
        visit(gate, name)
    return sorted(flags)


def main(root):
    rows = {}
    skipped = []
    errors = {}
    for path in sorted(root.rglob('*.json')):
        name = str(path.relative_to(root))
        try:
            d = json.loads(path.read_bytes())
            if not isinstance(d, dict):
                raise ValueError('expected object')
            if 'gates' not in d:
                skipped.append(name)
                continue
            rows[name] = signals(d)
        except (OSError, ValueError, AttributeError, TypeError) as exc:
            errors[name] = str(exc)
    print(json.dumps(dict(scope='inventory only; empty flags do not mean PASS',
                          counts=Counter(k for flags in rows.values() for k in flags),
                          rows=rows, skipped=skipped, errors=errors), sort_keys=True))
    return 2 if errors or not rows else 0


if __name__ == '__main__':
    if len(sys.argv) > 2:
        print('usage: audit_diff_history.py [directory]', file=sys.stderr)
        sys.exit(2)
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv) == 2 else Path(__file__).with_name('receipts')))
