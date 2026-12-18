"""Rebuild bidirectional play, host capacity and storage evidence offline."""
import argparse
from pathlib import Path
import tempfile

from beyond_objects import verify
import observation_view as view

REPORTS=("foundry181","observe182","switch183","bank184","viewers185")


if __name__=="__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    with tempfile.TemporaryDirectory() as root:
        verify(Path(root),REPORTS,181,{})
    if view.render()!=view.PAGE.read_bytes():
        raise ValueError("different tick explorer")
    print("docs/observation.html matched")
