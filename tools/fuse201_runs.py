"""Build standalone compiler consumers or attach the same four independent SPI jars to a lab host."""
from pathlib import Path
import subprocess
import tempfile

import lab
from vanilla127_build import jar

EXP=lab.ROOT/"experiments/201"
JAVA=[EXP/"Spec.java",EXP/"Plan.java"]
MODS=("Transfer","Display","Meter","Watch")


def sources():
    files=[Path(__file__),*JAVA,*(EXP/"mods"/(name+".java") for name in MODS)]
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in files}


def modules(dest,api):
    dest=Path(dest)
    dest.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        for name in MODS:
            out=Path(tmp)/name
            subprocess.run([lab.BIN/"javac","--release","21","-encoding","UTF-8","-proc:none",
                            "-cp",api,"-d",out,EXP/"mods"/(name+".java")],check=True)
            jar(dest/(name+".jar"),out,{"META-INF/services/chronon.fuse.Spec":f"mods.{name}\n".encode("ascii")})
    return lab.manifest(dest)
