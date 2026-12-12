"""Dependency check; no project binary or network required."""
import argparse
import json
import shutil
import sys
import subprocess
import tempfile
from pathlib import Path


def smoke_llvm(tools, elf_reader):
    """Compile two synthetic inputs; never load or execute generated code."""
    with tempfile.TemporaryDirectory(prefix='llvm-check-') as tmp:
        def run(name, *args, source=''):
            proc = subprocess.run([tools[name], *args], cwd=tmp, input=source,
                                  capture_output=True, text=True, timeout=20)
            if proc.returncode:
                raise ValueError(f'{name} rc={proc.returncode}: {proc.stderr[:400]}')
            return proc.stdout.strip()

        version = run('llvm-config', '--version')
        if not version:
            raise ValueError('llvm-config returned no version')
        run('clang', '-x', 'c', '-c', '-', '-o', 'a.o',
            source='int probe_a(void) { return 7; }')
        run('clang++', '-x', 'c++', '-c', '-', '-o', 'b.o',
            source='extern "C" int probe_a(); extern "C" int probe_b(){return probe_a();}')
        run('ld.lld', '-r', 'a.o', 'b.o', '-o', 'combined.o')
        symbols = {'probe_a', 'probe_b'}
        for name, option in [('llvm-readobj', '--symbols'), ('llvm-objdump', '-t')]:
            if not symbols.issubset(run(name, option, 'combined.o').split()):
                raise ValueError(f'{name}: missing probe symbols')
        with Path(tmp, 'combined.o').open('rb') as stream:
            elf = elf_reader(stream)
            table = elf.get_section_by_name('.symtab')
            if elf['e_type'] != 'ET_REL' or table is None:
                raise ValueError('expected a relocatable object with symbols')
            defined = {sym.name for sym in table.iter_symbols()
                       if sym['st_info']['type'] == 'STT_FUNC' and sym['st_shndx'] != 'SHN_UNDEF'}
            if not symbols.issubset(defined):
                raise ValueError('combined object lacks defined probe functions')
            return {'llvm_config_version': version, 'machine': elf['e_machine'],
                    'defined_functions': sorted(symbols), 'executed': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--require-llvm', action='store_true',
                        help='also require the optional LLVM command set on PATH')
    parser.add_argument('--smoke-llvm', action='store_true',
                        help='compile and relocatably link temporary synthetic C/C++ objects')
    args = parser.parse_args()
    args.require_llvm = args.require_llvm or args.smoke_llvm
    tools = {name: shutil.which(name) for name in
             ('llvm-config', 'clang', 'clang++', 'llvm-readobj', 'llvm-objdump', 'ld.lld')}
    result = {'python': sys.executable, 'python_version': sys.version.split()[0],
              'llvm_paths': tools, 'llvm_required': args.require_llvm, 'errors': []}
    ELFFile = None
    try:
        import elftools
        from elftools.elf.elffile import ELFFile
        result['pyelftools'] = {'path': elftools.__file__, 'version': getattr(elftools, '__version__', None)}
    except ImportError as exc:
        result['errors'].append('pyelftools: ' + str(exc))
    if args.require_llvm:
        result['errors'].extend('not on PATH: ' + name for name, path in tools.items() if not path)
    if args.smoke_llvm and ELFFile is not None and not result['errors']:
        from elftools.common.exceptions import ELFError
        try:
            result['llvm_smoke'] = smoke_llvm(tools, ELFFile)
        except (OSError, ValueError, ELFError, subprocess.TimeoutExpired) as exc:
            result['errors'].append('LLVM smoke: ' + str(exc))
    result['ok'] = not result['errors']
    print(json.dumps(result, sort_keys=True))
    return 0 if result['ok'] else 2


if __name__ == '__main__':
    sys.exit(main())
