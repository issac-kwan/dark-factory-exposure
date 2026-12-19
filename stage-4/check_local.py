"""Run application regressions that do not require an HTTP listener."""
from pathlib import Path
import sys
import unittest


def main():
    root = Path(__file__).resolve().parent
    suite = unittest.TestSuite()
    for path in sorted(root.glob('test_*.py')):
        if path.name != 'test_http.py':
            suite.addTests(unittest.defaultTestLoader.loadTestsFromName(path.stem))
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


if __name__ == '__main__':
    sys.exit(main())
