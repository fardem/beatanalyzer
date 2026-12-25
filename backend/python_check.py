"""
The Python versions BeatAnalyzer supports. Run by install_and_run before it creates venv:
python backend/python_check.py -> exit code 0 = tested, 1 = too old, 2 = newer than tested.
Written for old Python versions too (no f-strings): it has to run on the one it refuses.
"""

import sys

OLDEST = (3, 10)
NEWEST = (3, 13)
INSTALL = "Install Python 3.13 from https://www.python.org/downloads/ - it can stay next to the other one."


def check(version):
    """(code, message) for a version like sys.version_info; the message is empty when it is a tested one"""
    span = "Python %d.%d to %d.%d" % (OLDEST + NEWEST)
    this = "this is Python %d.%d.%d" % tuple(version[:3])
    if tuple(version[:2]) < OLDEST:
        return 1, "[ERROR] BeatAnalyzer needs %s, %s.\n[ERROR] %s" % (span, this, INSTALL)
    if tuple(version[:2]) > NEWEST:
        return 2, ("[WARNING] BeatAnalyzer is tested with %s, %s.\n[WARNING] PyTorch may come in an untested version or "
                   "without GPU support.\n[WARNING] %s" % (span, this, INSTALL))
    return 0, ""


if __name__ == "__main__":
    code, message = check(sys.version_info)
    if message:
        print(message)
    sys.exit(code)
