import sys
import unittest
import argparse
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
p=argparse.ArgumentParser();p.add_argument('--pattern',default='test_*.py');p.add_argument('--library-path',action='append',default=[]);a=p.parse_args()
for path in a.library_path:sys.path.insert(0,str(Path(path).resolve(strict=True)))
suite=unittest.defaultTestLoader.discover(str(root/'tests'),pattern=a.pattern)
result=unittest.TextTestRunner(verbosity=1).run(suite)
raise SystemExit(0 if result.wasSuccessful() else 1)
