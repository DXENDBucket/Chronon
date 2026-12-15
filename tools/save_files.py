"""Standalone level.dat replay, always in disposable temporary directories."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile

import deadlines as lab
import saves

PROBE = saves.EXP / "FileProbe.java"


def sources():
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
            for p in (PROBE, Path(__file__), lab.SNAPSHOT)}


def run(out):
    prior = json.loads((lab.EXP / "results/manifest.json").read_text())
    java = subprocess.check_output([lab.BIN / "java","-version"],stderr=subprocess.STDOUT,text=True)
    if lab.manifest(lab.LIBRARIES) != prior["libraries"] or java != prior["java"]:
        raise ValueError("runtime drift")
    out.mkdir(parents=True,exist_ok=False)
    lab.WORK.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        root = Path(tmp)
        cp = [root, lab.LIBRARIES / lab.NF.relative_to("libraries") / "neoforge-21.1.228-server.jar"]
        cp.extend(p for p in sorted(lab.LIBRARIES.rglob("*.jar"))
                  if not p.name.endswith(("-unpacked.jar","-slim.jar")))
        args = root / "cp.args"
        args.write_text('-cp "'+os.pathsep.join(p.as_posix() for p in cp)+'"\n', encoding="utf8")
        subprocess.run([lab.BIN/"javac","-proc:none","--release","21","@"+str(args),"-d",root,PROBE],check=True)
        for f in range(3):
            cwd = root / str(f)
            cwd.mkdir()
            with zipfile.ZipFile(lab.SNAPSHOT) as snap:
                (cwd / "level.dat").write_bytes(snap.read("level.dat"))
            subprocess.run([lab.BIN/"java",*lab.FLAGS,"@"+str(args),"FileProbe",str(f)],
                           cwd=cwd,timeout=180,check=True)
            data = (cwd / "files.csv").read_bytes()
            if len(data.splitlines()) != 221:
                raise ValueError("incomplete run")
            (out / f"files{f}.csv").write_bytes(data)
        meta = dict(sources=sources(), java=java, flags=lab.FLAGS, code=lab.digest(root/"FileProbe.class"),
                    files={p.name:lab.digest(p) for p in sorted(out.iterdir())})
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",newline="\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out",type=Path)
    run(cli.parse_args().out)
