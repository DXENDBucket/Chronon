"""Rebuild the Beyond Callbacks stage from recorded runs, including the physical inventories."""
import argparse
import tempfile
from pathlib import Path

from beyond_objects import verify

REPORTS=("gates131","direct132","cargo133","columns134","endurance135","matrix136","ceiling137","bridge138")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        verify(Path(tmp),REPORTS,131,{136:"replay.html"})
