"""Replay Beyond Tick and Demo 9 evidence in a clean checkout without Minecraft."""
import argparse
from pathlib import Path
import tempfile

from beyond_objects import verify
import tick_view as view

REPORTS=("loop214","ticks215","power216","net217","grid218")


if __name__=="__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    with tempfile.TemporaryDirectory() as root:
        verify(Path(root),REPORTS,214,{})
    if view.render()!=view.PAGE.read_bytes():
        raise ValueError("different tick explorer")
    print("docs/tick.html matched")
