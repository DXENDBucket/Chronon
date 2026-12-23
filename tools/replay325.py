"""Optional isolated comparison of the host's original and transformed priority methods."""
import argparse,hashlib,json,os,subprocess,tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
EXP=ROOT/"experiments/325"

def run(lib):
    server=json.loads((EXP/"runs/manifest.json").read_bytes())["server"]
    files={name[4:]:v for name,v in server.items() if name.startswith("lib/")}
    if not files or {p.name for p in lib.glob("*.jar")}!=set(files):raise ValueError("wrong seed/lib")
    for name,value in files.items():
        if hashlib.sha256((lib/name).read_bytes()).hexdigest()!=value:raise ValueError("wrong "+name)
    flag="--add-exports=java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED"
    paths=[f"experiments/325/{prefix}runs/{j}-dispatch.csv.gz" for prefix in ("","wide/") for j in ("0BM","1BM")]
    (ROOT/".local").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/".local") as tmp:
        cp=str(lib/"*")
        subprocess.run(["javac",flag,"-proc:none","-cp",cp,"-d",tmp,EXP/"Move.java",EXP/"Replay.java"],
                       cwd=ROOT,check=True)
        out=subprocess.check_output(["java",flag,"-Dmove325=true","-cp",tmp+os.pathsep+cp,
            "chronon.live.Replay",*paths],cwd=ROOT,text=True)
    if out.splitlines()[:6]!=(EXP/"replay.txt").read_text().splitlines()[:6]:
        raise ValueError("unexpected dispatch result")
    print(out,end="")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("lib",type=Path)
    run(p.parse_args().lib.resolve())
