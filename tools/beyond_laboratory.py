"""Rebuild all four rounds and their offline inspector, without game files, API or JDK."""
import argparse
from pathlib import Path
import tempfile
from beyond_objects import verify,ROOT
import workshop_view

REPORTS=("play172","fleet173","checkpoint174","mix175")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        verify(Path(tmp),REPORTS,172,{})
    if workshop_view.render()!=(ROOT/"docs/workshop.html").read_bytes():
        raise ValueError("different workshop explorer")
    print("docs/workshop.html matched")
