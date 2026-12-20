"""Read the sealed Demo 12 world without starting Java or importing the installed launcher."""
import argparse
import gzip
import json
from pathlib import Path
import struct

from line48_report import nbt
from line48_runs import check
import lab


def positions(data):
    kind,words=nbt.compound(gzip.decompress(data))[b"data"][1][b"Forced"]
    check(kind==12 and len(words)%8==0,"Forced is not a long array")
    return sorted((x,z) for z,x in struct.iter_unpack(">ii",words))


def verify(home):
    check(not (home/"session.open").exists(),"only inspect a cleanly stopped demo")
    install=home/"install.json"
    lock=json.loads(install.read_text(encoding="utf8"))
    seal=json.loads((home/"sealed.json").read_text(encoding="utf8"))
    check(lock["format"]==12 and lab.digest(install)==seal["install"],"Demo 12 install seal")
    world=home/"world"
    for key in ("level.dat","data/chunks.dat"):
        check(lab.digest(world/key)==seal["files"][key],"unsealed "+key)
    forced=positions((world/"data/chunks.dat").read_bytes())
    check(not forced,"remaining forced chunks "+str(forced))
    level=nbt.compound(gzip.decompress((world/"level.dat").read_bytes()))
    check(level[b"Data"][1][b"GameRules"][1][b"spawnChunkRadius"]==(8,b"0"),"spawnChunkRadius")
    check(not (home/"session.open").exists(),"unexpected start")
    print("Demo 12 | Forced=[] | spawnChunkRadius=0 | stopped and sealed")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("home",type=Path)
    verify(parser.parse_args().home)
