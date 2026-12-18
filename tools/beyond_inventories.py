"""Regenerate Beyond Inventories from checked-in ledgers and compare every output byte."""
import argparse
import tempfile
from pathlib import Path

from beyond_objects import verify

REPORTS=("shared139","projection140","borrow141","group142","wide143","partition144","deep145",
         "overlay146","scale147","migration148")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        verify(Path(tmp),REPORTS,139,{146:"pulse.html"})
