"""Rebuild representation, storage and player interaction evidence offline."""
import argparse
from pathlib import Path
import tempfile

from beyond_objects import verify
import representation_view as view

REPORTS=("record176","outlet177","cohort178","parallel179","stock180")


if __name__=="__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    with tempfile.TemporaryDirectory() as root:
        verify(Path(root),REPORTS,176,{})
    if view.render()!=view.PAGE.read_bytes():
        raise ValueError("different tick explorer")
    print("docs/representation.html matched")
