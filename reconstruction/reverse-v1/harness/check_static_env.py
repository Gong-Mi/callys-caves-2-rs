"""Read-only dependency check; no project binary or network required."""
import argparse
import json
import shutil
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--require-llvm', action='store_true',
                        help='also require the optional LLVM command set on PATH')
    args = parser.parse_args()
    tools = {name: shutil.which(name) for name in
             ('llvm-config', 'clang', 'clang++', 'llvm-readobj', 'llvm-objdump', 'ld.lld')}
    result = {'python': sys.executable, 'python_version': sys.version.split()[0],
              'llvm_paths': tools, 'llvm_required': args.require_llvm, 'errors': []}
    try:
        import elftools
        from elftools.elf.elffile import ELFFile
        result['pyelftools'] = {'path': elftools.__file__, 'version': getattr(elftools, '__version__', None)}
    except ImportError as exc:
        result['errors'].append('pyelftools: ' + str(exc))
    if args.require_llvm:
        result['errors'].extend('not on PATH: ' + name for name, path in tools.items() if not path)
    result['ok'] = not result['errors']
    print(json.dumps(result, sort_keys=True))
    return 0 if result['ok'] else 2


if __name__ == '__main__':
    sys.exit(main())
