"""Repeat the first round-195 drive after allowing >10 s real time before the sprint."""
import argparse
import json
from pathlib import Path
from unittest.mock import patch
import time

import cut195_runs as d

WAIT=11


def source():
    return d.lab.digest(Path(__file__))


def run(out,port,player):
    start=d.Capture.sync
    delays=[]

    def later(self,*commands):
        if "tick sprint 6500t" in commands:
            t=time.perf_counter_ns()
            time.sleep(WAIT)  # The server continues at its normal 20 TPS.
            delays.append(time.perf_counter_ns()-t)
        return start(self,*commands)

    with patch.object(d.Capture,"sync",later):
        d.run(out,port,player)
    path=out/"manifest.json"
    meta=json.loads(path.read_bytes())
    meta["control"]={"delay_ns":delays,"source":source()}
    path.write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--port",type=int,default=25583)
    p.add_argument("--player-case",action="store_true")
    args=p.parse_args()
    run(args.output,args.port,args.player_case)
