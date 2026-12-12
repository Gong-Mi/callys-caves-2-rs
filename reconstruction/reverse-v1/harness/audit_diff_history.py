"""Inventory historical gate signals. No execution, no equivalence verdict."""
import json
import argparse
import sys
from pathlib import Path
from collections import Counter


PROFILES = {
    'identity': {'identity'},
    'split_identity': {'float_identity', 'int_identity', 'string_identity'},
    'call_contract': {'early_returns', 'c_no_call_correct', 'c_calls_correct'},
    'lifecycle_contract': {'create_chain', 'c_create', 'c_dispose_owns1',
                           'c_dispose_owns0', 'c_null', 'c_free_order'},
}


def profile(gates):
    return next((name for name, required in PROFILES.items()
                 if required.issubset(gates)), 'unknown')


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'duplicate key: {key}')
        result[key] = value
    return result


def signals(d):
    flags = set()
    if d.get('status') == 'FAIL':
        flags.add('reported_failure')
    if d.get('result', {}).get('mismatches'):
        flags.add('result_mismatch')
    gates = d['gates']
    if not isinstance(gates, dict) or not gates:
        raise ValueError('empty or invalid gates')
    kind = profile(gates)
    if kind == 'unknown':
        flags.add('no_identity_gate')
    elif kind.endswith('_contract'):
        flags.add('specialized_only:' + kind)
    for name in PROFILES.get(kind, set()):
        gate = gates[name]
        if not isinstance(gate, dict) or type(gate.get('pass')) is not bool:
            flags.add('unmeasured:' + name)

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
            if key == 'teeth':
                for field in ('caught', 'caught_cases'):
                    if field in node and not (node[field] is True or
                            (type(node[field]) is int and node[field] > 0)):
                        flags.add('uncaught:teeth')
            if node.get('mismatches'):
                flags.add('mismatch:' + key)
            for value in node.values():
                visit(value, key)
    for name, gate in gates.items():
        visit(gate, name)
    return sorted(flags)


def main(root, strict=False):
    profiles = {}
    rows = {}
    skipped = []
    errors = {}
    for path in sorted(root.rglob('*.json')):
        name = str(path.relative_to(root))
        try:
            d = json.loads(path.read_bytes(), object_pairs_hook=unique_keys)
            if not isinstance(d, dict):
                raise ValueError('expected object')
            if 'gates' not in d:
                skipped.append(name)
                continue
            rows[name] = signals(d)
            profiles[name] = profile(d['gates'])
        except (OSError, ValueError, AttributeError, TypeError) as exc:
            errors[name] = str(exc)
    print(json.dumps(dict(scope='inventory only; empty flags do not mean PASS',
                          counts=Counter(k for flags in rows.values() for k in flags),
                          profiles=profiles, rows=rows, skipped=skipped, errors=errors), sort_keys=True))
    if errors or not rows:
        return 2
    return int(strict and bool(skipped or any(rows.values())))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', nargs='?', type=Path, default=Path(__file__).with_name('receipts'))
    parser.add_argument('--strict', action='store_true', help='exit 1 for any flags or skipped files; not an equivalence check')
    args = parser.parse_args()
    sys.exit(main(args.directory, args.strict))
