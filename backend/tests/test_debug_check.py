"""Tests for backend/debug_check.py (report of debug_system.bat)."""

import os
import subprocess
import sys
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "debug_check.py")


class DebugCheckTests(unittest.TestCase):
    def test_version_of_a_package_without_version_attribute(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "beat_this"))
            open(os.path.join(tmp, "beat_this", "__init__.py"), "w").close()
            info = os.path.join(tmp, "beat_this-9.8.7.dist-info")
            os.makedirs(info)
            with open(os.path.join(info, "METADATA"), "w", encoding="utf-8") as f:
                f.write("Metadata-Version: 2.1\nName: beat-this\nVersion: 9.8.7\n")
            out = subprocess.run([sys.executable, SCRIPT], env={**os.environ, "PYTHONPATH": tmp},
                                 capture_output=True, text=True, timeout=300).stdout
        self.assertRegex(out, r"\[OK\] +CPJKU beat_this +\(version 9\.8\.7\)")


if __name__ == "__main__":
    unittest.main()
