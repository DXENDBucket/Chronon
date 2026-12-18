"""Repeat only the largest rectangle, reversing order first. Keep the original two JVMs intact."""
import argparse
from pathlib import Path

from expand167_runs import Trial,hashes


class High(Trial):
    def __init__(self):
        super().__init__(64)
        config=next(iter(self.JOBS.values()))
        self.JOBS={f"{i}A167{a}":config for i,order in enumerate(("CP","PC"),1) for a in order}

    def sources(self):
        return super().sources()|hashes(Path(__file__))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    High().run(parser.parse_args().output/"repeat/runs")
