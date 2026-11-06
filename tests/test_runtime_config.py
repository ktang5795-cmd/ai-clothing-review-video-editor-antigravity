import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.runtime_config import RuntimeConfigError, load_runtime_config, resolve_executable


class RuntimeConfigTests(unittest.TestCase):
    def test_missing_local_config_is_allowed(self):
        with TemporaryDirectory(dir=Path.cwd()) as directory:
            self.assertEqual(load_runtime_config(Path(directory) / "missing.json"), {})

    def test_invalid_config_fails_clearly(self):
        with TemporaryDirectory(dir=Path.cwd()) as directory:
            path = Path(directory) / "runtime.json"
            path.write_text("[]", encoding="utf-8")
            with self.assertRaises(RuntimeConfigError):
                load_runtime_config(path)

    def test_explicit_executable_path_resolves(self):
        self.assertEqual(resolve_executable(sys.executable, "python"),
                         str(Path(sys.executable).resolve()))
