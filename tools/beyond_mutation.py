"""Rebuild every Beyond Mutation table using only the standard library and versioned inputs."""
import argparse
from pathlib import Path
import tempfile
from beyond_objects import verify,ROOT
import mutation_view

REPORTS=("supply165","mutate166","expand167","sustain168","demo169","drain170","terminal171")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        verify(Path(tmp),REPORTS,165,{})
    if mutation_view.render()!=(ROOT/"docs/mutation.html").read_bytes():
        raise ValueError("different boundary explorer")
    print("docs/mutation.html matched")
