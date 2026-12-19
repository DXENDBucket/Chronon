"""Replay Beyond Ownership and cold storage evidence in a clean checkout without Minecraft."""
import argparse
from pathlib import Path
import tempfile

from beyond_objects import verify
import ownership_view as view

REPORTS=("bound192","owner193","buildable194","cut195","island196","wired197","factory198","fan199")


if __name__=="__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    with tempfile.TemporaryDirectory() as root:
        verify(Path(root),REPORTS,192,{})
    if view.render()!=view.PAGE.read_bytes():
        raise ValueError("different ownership explorer")
    print("docs/ownership.html matched")
