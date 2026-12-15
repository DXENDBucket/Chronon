"""Reproduce the no-wait checkpoint counterexample without touching the player's world."""
import argparse
import csv
import json
import re
from pathlib import Path

import saves


def reproduce(out):
    # Change only the fixture barrier. Leave all Minecraft save flags alone.
    saves.lab.FLAGS = [*saves.lab.FLAGS, "-Dchronon.noWait=true"]
    try:
        saves.run(out, True)
    except RuntimeError as err:
        log = saves.lab.WORK / "save15-reload-0.log"
        if err.args != (log,):
            raise
        text = log.read_text(encoding="utf8", errors="replace")
        match = re.search(r"java.lang.AssertionError: missing BlockPos\{[^}]+\}", text)
        if not match:
            raise
        with (out / "events0.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        single = rows[2]
        if (single["target"], single["dirty"], single["blocked"], single["submitted"]) != ("1","1","1","0"):
            raise
        details = dict(sources=saves.sources(), flags=saves.lab.FLAGS, failure=match[0],
                       files={p.name:saves.lab.digest(p) for p in sorted(out.iterdir())})
        (out / "counterexample.json").write_text(json.dumps(details, indent=2)+"\n", newline="\n")
        print("Reproduced", match[0])
    else:
        print("Checkpoint reloaded successfully. Inspect actual cooldowns and submission counts.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    reproduce(parser.parse_args().out)
