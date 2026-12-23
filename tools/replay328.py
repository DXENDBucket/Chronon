"""Run real aqe/bpj response paths without starting a game or attaching the other probes."""
import argparse,hashlib,json,os,subprocess,tempfile,zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
EXP=ROOT/"experiments/328"

def run(seed):
    files=json.loads((EXP/"runs/manifest.json").read_bytes())["server"]
    jars={k for k in files if k.startswith("lib/") and k.endswith(".jar")}
    if not jars or {p.relative_to(seed).as_posix() for p in (seed/"lib").glob("*.jar")}!=jars:
        raise ValueError("seed/lib")
    for name in jars|{"chronon.jar"}:
        if hashlib.sha256((seed/name).read_bytes()).hexdigest()!=files[name]:raise ValueError(name)
    flag="--add-exports=java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED"
    (ROOT/".local").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/".local") as tmp:
        cp=os.pathsep.join([str(seed/"chronon.jar"),str(seed/"lib/*")])
        subprocess.run(["javac",flag,"-proc:none","-cp",cp,"-d",tmp,EXP/"TrialAgent.java",EXP/"Replay.java"],
                       cwd=tmp,check=True)
        with zipfile.ZipFile(Path(tmp)/"test.jar","w") as z:
            z.writestr("META-INF/MANIFEST.MF","Manifest-Version: 1.0\nPremain-Class: chronon.live.TrialAgent\n\n")
            z.write(Path(tmp)/"chronon/live/TrialAgent.class","chronon/live/TrialAgent.class")
        for enabled in ("false","true"):
            subprocess.run(["java",flag,"-javaagent:test.jar","-Ddirect328="+enabled,"-cp",cp,"chronon.live.TrialAgent"],
                           cwd=tmp,check=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("seed",type=Path)
    run(p.parse_args().seed.resolve())
