"""Rebuild the eight Beyond Serialization experiments and their timing explorer offline."""
import argparse
from pathlib import Path
import tempfile
from beyond_objects import verify,ROOT
import serialization_view
import switch164_view

REPORTS=("packed157","blast158","deep159","scale160","scale161","cold162","names163","switch164")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        verify(Path(tmp),REPORTS,157,{})
    if serialization_view.render()!=(ROOT/"docs/serialization.html").read_bytes():
        raise ValueError("different depth explorer")
    print("docs/serialization.html matched")
    if switch164_view.render()!=(ROOT/"docs/crossover.html").read_bytes():
        raise ValueError("different crossover explorer")
    print("docs/crossover.html matched")
