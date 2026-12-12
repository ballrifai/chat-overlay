import subprocess
import sys
import unittest
from pathlib import Path


class BenchmarkTests(unittest.TestCase):
    def test_optimized_python_still_calls_windows(self):
        code = """
from types import SimpleNamespace
from tools import benchmark as b
process = SimpleNamespace(_handle=-1)  # current process on Windows
if b.memory(process)[2] <= 0:
    raise RuntimeError("Missing working set")
for read in (b.memory, b.cpu):
    try:
        read(SimpleNamespace(_handle=0))
    except OSError:
        continue
    raise RuntimeError("Invalid handle was ignored")
"""
        subprocess.run([sys.executable, "-B", "-O", "-c", code],
                       cwd=Path(__file__).resolve().parents[1], check=True)
