"""Build the pinned Demo 12 profile alongside the immutable Demo 11 client."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch
import client11_installer as legacy
from client11_installer import base

ROOT=base.ROOT
SRC=ROOT/"chronon-loader/client12/src"
RELEASE=ROOT/"dist/chronon-installer-1.21.1-demo12.jar"
PREFIX=base.PREFIX
ADAPTERS=base.ADAPTERS
MODEL=(*legacy.MODEL,"Remote","Remote$Status","WorkshopBudget")
JDK=Path(os.environ.get("JDK21",os.environ.get("JAVA_HOME","C:/Program Files/Java/jdk-21")))


def build(jdk,game=base.GAME,brigadier=base.BRIGADIER):
    # Reuse 10's installer, hourglass and command UI model without editing any of its archived sources.
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        for name in ("src","minecraft"):
            src=root/name
            src.mkdir()
            for source in (base.SRC.parent/name).glob("*.java"):
                if source.name=="ChrononScreen.java": continue
                text=source.read_text(encoding="utf8")
                if source.name=="Glass.java":
                    if text.count('DEMO="10"')!=1: raise ValueError("glass version")
                    text=text.replace('DEMO="10"','DEMO="12"')
                if source.name=="Install.java":
                    if text.count("0.10.0")!=3: raise ValueError("library version")
                    text=text.replace("0.10.0","0.12.0")
                (src/source.name).write_text(text,encoding="utf8",newline="\n")
            if name=="src": shutil.copyfile(legacy.SRC/"Diagnostics.java",src/"Diagnostics.java")
            for extra in (SRC.parent/name).glob("*.java"):
                if (src/extra.name).exists(): raise ValueError("duplicate "+extra.name)
                shutil.copyfile(extra,src/extra.name)
        with patch.multiple(base,SRC=root/"src",MODEL=MODEL):
            return base.build(jdk,game,brigadier)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--jdk",type=Path,default=JDK)
    p.add_argument("--client",type=Path,default=base.GAME)
    p.add_argument("--brigadier",type=Path,default=base.BRIGADIER)
    p.add_argument("--output",type=Path,default=RELEASE)
    p.add_argument("--check",action="store_true")
    a=p.parse_args()
    payload=build(a.jdk,a.client,a.brigadier)
    if a.check:
        if a.output.read_bytes()!=payload: raise ValueError("installer mismatch")
    else:
        a.output.parent.mkdir(parents=True,exist_ok=True)
        with a.output.open("xb") as stream: stream.write(payload)
    print(hashlib.sha256(payload).hexdigest(),a.output)
