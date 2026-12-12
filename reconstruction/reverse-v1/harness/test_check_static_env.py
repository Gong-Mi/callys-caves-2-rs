"""Portable unit tests for the static environment check CLI."""
import contextlib
import io
import json
import runpy
import sys
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = str(Path(__file__).resolve().with_name("check_static_env.py"))
LLVM_TOOLS = ("llvm-config", "clang", "clang++", "llvm-readobj", "llvm-objdump", "ld.lld")


class CheckStaticEnvTests(unittest.TestCase):
    def invoke(self, require_llvm=False, dependency_error=None, missing_tools=()):
        output = io.StringIO()
        found = {name: (None if name in missing_tools else "/fake/bin/" + name)
                 for name in LLVM_TOOLS}

        def fake_import(name, *args, **kwargs):
            if name == "elftools" or name.startswith("elftools."):
                if dependency_error is not None:
                    raise dependency_error
                if name == "elftools":
                    module = mock.MagicMock()
                    module.__file__ = "/fake/site-packages/elftools/__init__.py"
                    module.__version__ = "test-version"
                    return module
                return mock.MagicMock()
            return original_import(name, *args, **kwargs)

        original_import = __import__
        argv = [SCRIPT] + (["--require-llvm"] if require_llvm else [])
        exit_code = 0
        with mock.patch.object(sys, "argv", argv), \
             mock.patch("builtins.__import__", side_effect=fake_import), \
             mock.patch("shutil.which", side_effect=lambda name: found.get(name)), \
             contextlib.redirect_stdout(output):
            try:
                namespace = runpy.run_path(SCRIPT, run_name="__main__")
            except SystemExit as exc:
                exit_code = exc.code
                namespace = {}
        return namespace, json.loads(output.getvalue()), exit_code

    def test_default_succeeds_with_dependency_and_tools(self):
        _, result, exit_code = self.invoke()
        self.assertEqual(exit_code, 0)
        self.assertTrue(result["ok"])
        self.assertFalse(result["llvm_required"])
        self.assertEqual(result["pyelftools"]["version"], "test-version")
        self.assertEqual(set(result["llvm_paths"]), set(LLVM_TOOLS))

    def test_default_reports_missing_python_dependency(self):
        _, result, exit_code = self.invoke(dependency_error=ModuleNotFoundError("No module named 'elftools'"))
        self.assertEqual(exit_code, 2)
        self.assertFalse(result["ok"])
        self.assertTrue(any(error.startswith("pyelftools: No module named") for error in result["errors"]))

    def test_require_llvm_reports_each_missing_command(self):
        missing = ("clang", "llvm-objdump")
        _, result, exit_code = self.invoke(require_llvm=True, missing_tools=missing)
        self.assertEqual(exit_code, 2)
        self.assertFalse(result["ok"])
        self.assertTrue(result["llvm_required"])
        self.assertEqual(result["errors"], ["not on PATH: " + name for name in missing])

    def test_require_llvm_succeeds_when_dependency_and_commands_exist(self):
        _, result, exit_code = self.invoke(require_llvm=True)
        self.assertEqual(exit_code, 0)
        self.assertTrue(result["ok"])
        self.assertEqual(result["errors"], [])
        self.assertTrue(result["llvm_required"])


if __name__ == "__main__":
    unittest.main()
