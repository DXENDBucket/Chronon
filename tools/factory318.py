"""Stage a new experiment from a fresh paid #214 run, keeping historical reference checks intact."""
from pathlib import Path
from unittest.mock import patch
import argparse,json,os,platform,shutil,subprocess
import cover219_runs as base
from cover219_runs import lab,check
from traffic213_report import seed
from layer276_runs import contract

def audit(cache,records):
    world=cache/"seed/world"
    state=cache/"state.json"
    data=json.loads(state.read_bytes())
    check(data["sources"]==base.prev.sources() and not data["clients"],"need a seed-only loop214 run")
    check(data["snapshot"]==lab.manifest(world) and data["files"]==lab.manifest(records),"input changed")
    check(all(k.startswith("seedGI") for k in data["files"]),"mixed production")
    check(data["flags"]==lab.FLAGS and data["java"]==subprocess.check_output(
        [lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True),"runtime changed")
    print(seed(records),contract(world))
    return data,lab.digest(state)

def prepare(cache,records,dest,runner,port):
    data,identity=audit(cache,records)
    check(runner.base is base and base.online.client.Client.__enter__.__module__=="qa_pointer","client boundary")
    check(1024<=port<=65535 and not dest.exists() and dest.is_relative_to(lab.WORK.resolve()),"new local path")
    root=dest/"cache"
    out=dest/"results-cache/runs"
    root.mkdir(parents=True)
    out.mkdir(parents=True)
    home=root/"seed"
    with patch.dict(os.environ,JDK_JAVA_OPTIONS="--add-exports="+base.q.build.base.EXPORT):
        server=base.q.build.install(home,extra=runner.instrument)
    shutil.copyfile(base.prev.SITES,home/"sites214.txt")
    vc,sdk=base.phase.native(root)
    shutil.copyfile(root/"counter.dll",home/"counter.dll")
    server.update({"sites214.txt":lab.digest(base.prev.SITES),"counter.dll":lab.digest(home/"counter.dll"),
                   "compiler":vc,"sdk":sdk})
    shutil.copytree(cache/"seed/world",home/"world")
    check(lab.manifest(home/"world")==data["snapshot"],"changed world")
    (home/"prepared").write_text("Chronon live 1.21.1\n",encoding="ascii")
    for name in data["files"]:shutil.copyfile(records/name,out/name)
    check(data["files"]==lab.manifest(out),"changed records")
    info=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
              java=data["java"],os=platform.platform(),cpu=platform.processor(),server=server,
              flags=lab.FLAGS,rebuilt_seed_sha256=identity,preparation_sha256=lab.digest(Path(__file__)),
              snapshot=data["snapshot"],clients={},port=port,files=data["files"],
              sources=runner.sources(),jobs=runner.JOBS)
    (root/"state.json").write_text(json.dumps(info,indent=2),encoding="utf8")
    print("Staged",out,root)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache",type=Path)
    p.add_argument("records",type=Path)
    p.add_argument("--stage",type=Path,help="new destination under .local")
    p.add_argument("--round",type=int,choices=(318,319))
    p.add_argument("--port",type=int,default=25318)
    a=p.parse_args()
    if a.stage is None:audit(a.cache,a.records)
    else:
        if a.round is None:p.error("--stage requires --round")
        if a.round==318:import admission318_runs as runner
        else:import retry319_runs as runner
        prepare(a.cache,a.records,a.stage.resolve(),runner,a.port)
