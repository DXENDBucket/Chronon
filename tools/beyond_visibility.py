"""Replay Beyond Visibility and cold storage evidence in a clean checkout without Minecraft."""
import argparse
from pathlib import Path
import tempfile

from beyond_objects import verify
import visibility_view as view

REPORTS=("visible207","range208","depot209","epoch210","window211","bin212","traffic213")


if __name__=="__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    with tempfile.TemporaryDirectory() as root:
        verify(Path(root),REPORTS,207,{})
    if view.render()!=view.PAGE.read_bytes():
        raise ValueError("different visibility explorer")
    print("docs/visibility.html matched")
