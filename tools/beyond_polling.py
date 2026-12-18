"""Replay Beyond Polling and cold storage evidence in a clean checkout without Minecraft."""
import argparse
from pathlib import Path
import tempfile

from beyond_objects import verify
import polling_view as view

REPORTS=("direct186","replay187","industrial188","dirty189","vault190","restore191")


if __name__=="__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    with tempfile.TemporaryDirectory() as root:
        verify(Path(root),REPORTS,186,{})
    if view.render()!=view.PAGE.read_bytes():
        raise ValueError("different polling explorer")
    print("docs/polling.html matched")
