"""Backup a clean Demo 6 installation or restore one complete generation into a fresh directory."""
import argparse
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import restore191 as cold
import workshop_server as qa

LIVE=Path(__file__).resolve().parents[1]/"chronon-loader/buildable/live.py"


@contextmanager
def controller():
    # Version check stays active. Use the repository's known launcher, not a script supplied by a store.
    with patch.multiple(cold,LIVE=LIVE,rt=qa.runtime(LIVE.parent)):
        yield cold


def backup(home,store):
    with controller() as tool:
        return tool.backup(home,store)


def restore(home,store,target,key):
    with controller() as tool:
        return tool.restore(home,store,target,key)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    commands=p.add_subparsers(dest="mode",required=True)
    for name in ("save","restore"):
        cmd=commands.add_parser(name)
        cmd.add_argument("home",type=Path)
        cmd.add_argument("store",type=Path)
        if name=="restore":
            cmd.add_argument("key")
            cmd.add_argument("target",type=Path)
    args=p.parse_args()
    if args.mode=="save":
        print(backup(args.home,args.store))
    else:
        print(restore(args.home,args.store,args.target,args.key))
