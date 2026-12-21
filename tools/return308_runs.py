"""Cold reopen the six stopped first-use snapshots without either experimental change."""
from pathlib import Path
from unittest.mock import patch
import argparse
import walking305_runs as w
import first307_runs as d
from walking305_runs import lab,old,qa_pointer

EXP=lab.ROOT/"experiments/308"
JOBS={"P0":"0BM","P1":"1BM","E0":"6BM","E1":"7BM","L0":"8BM","L1":"9BM"}


def sources():
    return w.sources()|d.sources()|{f.relative_to(lab.ROOT).as_posix():lab.digest(f)
                                    for f in (Path(__file__),EXP/"Plan.md")}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("output","cache","minecraft","client","version","input"):parser.add_argument(arg,type=Path)
    parser.add_argument("--port",type=int,default=25308)
    parser.add_argument("--jobs",nargs="+",choices=JOBS,default=list(JOBS))
    qa_pointer.agent()
    with patch.object(old,"JOBS",JOBS),patch.object(old,"sources",sources),patch.object(
            old,"agent",w.agent),patch.object(old,"trial",w.trial):
        old.run(parser.parse_args())
