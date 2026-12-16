"""Follow-up to experiment 32: vary the cut point on the exact same byte array."""
import argparse
import json
from pathlib import Path
import tempfile

import sync_runs as base
from sync_runs import lab,execute,FLAGS,FORKS

CUTS=(10,822,1634,1644)


def generate():
    """Retain the frozen trial clocks. Change only emission and its shape check."""
    code=base.JAVA[0].read_text(encoding="utf8")
    start=code.index("    // Own and close")
    end=code.index("    static final class Sample",start)
    method="""    static final int[] CUTS={10,822,1634,1644};
    static void emit(OutputStream file,Input input,int mode) throws IOException {
        try (file) {
            int cut=CUTS[mode];
            file.write(input.packed,0,cut);
            if (cut<input.packed.length) file.write(input.packed,cut,input.packed.length-cut);
        }
    }

"""
    a=code.index("            boolean split=")
    b=code.index("                throw new AssertionError(\"unexpected stream shape",a)
    check="""            int cut=CUTS[s.mode],n=input.packed.length;
            if (s.firstBytes!=cut || s.secondBytes!=n-cut ||
                s.writes!=(cut<n?2:1) || s.closes!=1 || s.flushes!=0)
"""
    return code[:start]+method+code[end:a]+check+code[b:]


def sources():
    return {**base.sources(),"tools/sync_cuts.py":lab.digest(Path(__file__))}


def plan(fork,phase):
    return base.plan(fork+FORKS,phase)


def run(out):
    data=base.fixture()
    if data["packed"]!=CUTS[-1]:
        raise ValueError("unexpected input size")
    java=lab.BIN/"java"
    meta=dict(base=execute("git","rev-parse","HEAD"),sources=sources(),flags=FLAGS,seed=base.SEED,
              input=data,java=execute(java,"-version"),javac=execute(lab.BIN/"javac","-version"),
              cuts=CUTS,runs=[])
    lab.WORK.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        source=Path(tmp)/"Sync32.java"
        source.write_text(generate(),encoding="utf8",newline="\n")
        meta["generated"]=lab.digest(source)
        classes=Path(tmp)/"classes"
        classes.mkdir()
        execute(lab.BIN/"javac","--release","21","-encoding","UTF-8","-d",classes,source)
        meta["classes"]=lab.manifest(classes)
        out.mkdir(parents=True,exist_ok=False)
        for fork in range(FORKS):
            orders=[plan(fork,p) for p in (0,1)]
            print("Cut-point check",fork,flush=True)
            with tempfile.TemporaryDirectory(dir=tmp) as root:
                check=execute(java,*FLAGS,"-cp",classes,"Sync32",base.FIXTURE,root,str(fork),*orders,out/f"{fork}.csv")
                if any(Path(root).iterdir()) or not check.startswith(f"SYNC32_OK 640 {data['packed']} {data['raw']} "):
                    raise ValueError(check)
                meta["runs"].append(dict(fork=fork,orders=orders,check=check))
        if meta["sources"]!=sources():
            raise ValueError("sources changed")
        meta["files"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output.resolve())
