"""Replay Beyond Host and cold storage evidence in a clean checkout without Minecraft."""
import argparse
from pathlib import Path
import tempfile

from beyond_objects import verify
import host_view as view

REPORTS=("phase200","fuse201","network202","epoch203","joint204","line205","grid206")


if __name__=="__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    with tempfile.TemporaryDirectory() as root:
        verify(Path(root),REPORTS,200,{})
    if view.render()!=view.PAGE.read_bytes():
        raise ValueError("different host explorer")
    print("docs/host.html matched")
