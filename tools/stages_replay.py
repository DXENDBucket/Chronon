"""Experiment 35. Repeat the independent writer with the host's DEFLATE timers."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

import stages_runs as host
import release_runs as ref
from release_runs import lab,FLAGS,execute,fixture,sync


def sources():
    extra=[Path(__file__),Path(host.__file__),host.EXTRA[0]]
    return {**ref.sources(),**{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in extra}}


def plan(f):
    # Same eight warm-up windows as experiment 34. Hold metadata and arrivals fixed.
    return ref.order(f)[:8]+"6666"


def generate():
    src=ref.JAVA[-1].read_text(encoding="utf8")
    probe=host.EXTRA[0].read_text(encoding="utf8")
    span=probe[probe.index("    static final class Span"):probe.index("    static void init()")]
    clock=probe[probe.index("    static final class Deflate"):probe.index("    public static DeflaterOutputStream")]
    extra=span+clock+"""
    static final String order=System.getProperty("chronon.measure");
    static final StringBuilder detail=new StringBuilder(
        "window,index,calls,tail_calls,bytes,in_tag,in_tail,finish,deflate_cpu,finish_cpu\\n");
    """
    for old,new in [
        ("    static final class Chunk",extra+"static final class Chunk"),
        ("        Chunk() { super(8096); }",
         "        final Span s;\n        Chunk(Span s) { super(8096); this.s=s; }"),
        ("new Chunk().pack(tags[i])","new Chunk(null).pack(tags[i])"),
        ("new BufferedOutputStream(new DeflaterOutputStream(this))",
         "new BufferedOutputStream(s==null ? new DeflaterOutputStream(this) : new Deflate(this,s))"),
        ("                NbtIo.write(tag,out);",
         "                if (s!=null) s.index=3;\n                NbtIo.write(tag,out);\n"
         "                if (s!=null) s.index=4;"),
        ("        long anchor;","        long anchor;\n        final Span[] spans=new Span[N];"),
        ("new Chunk().pack(input.tags[i])","new Chunk(spans[i]).pack(input.tags[i])"),
        ("            for (int i=0;i<N;i++) {\n                region.append",
         """            for (int i=0;i<N;i++) {
                var s=spans[i];
                if (s!=null) {
                    if (s.finishes!=1 || s.calls==0) throw new AssertionError("missing detail");
                    if (w>=0) detail.append(w+","+i+","+s.calls+","+s.tailCalls+","+s.bytes+","+s.inTag+","+
                        s.inTail+","+s.finish+","+s.deflateCpu+","+s.finishCpu+"\\n");
                }
                region.append"""),
        ("            writer=new Writer(plan,file,arm);",
         "            writer=new Writer(plan,file,arm);\n"
         "            if ((arm&4)!=0 && (w<0 || order.charAt(w)=='1'))\n"
         "                for (int i=0;i<N;i++) writer.spans[i]=new Span();"),
        ('        Files.writeString(out.resolve("files.csv")',
         '        Files.writeString(out.resolve("probe.csv"),detail,CREATE_NEW);\n'
         '        Files.writeString(out.resolve("files.csv")'),
    ]:
        if src.count(old)!=1:
            raise ValueError(old)
        src=src.replace(old,new)
    return src


def build(tmp):
    p=tmp/"Release34.java"
    p.write_text(generate(),encoding="utf8",newline="\n")
    previous=ref.JAVA
    try:
        ref.JAVA=[*previous[:-1],p]
        return ref.compile_probe(tmp)
    finally:
        ref.JAVA=previous


def run(out):
    out=out.resolve()
    java=lab.BIN/"java"
    times=ref.schedule()
    meta=dict(base=execute("git","rev-parse","HEAD"),sources=sources(),flags=FLAGS,
              input=sync.fixture(),java=execute(java,"-version"),javac=execute(lab.BIN/"javac","-version"),
              times=fixture.sha(times),runs=[])
    lab.WORK.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as folder:
        tmp=Path(folder)
        meta["region"]=fixture.prepare(tmp=tmp)
        (tmp/"times").write_bytes(times)
        args,classes,meta["libraries"]=build(tmp)
        meta["classes"]=lab.manifest(classes)
        cmd=[java,*FLAGS,"@"+str(args)]
        meta["guards"]=execute(*cmd,"FrameCheck",sync.FIXTURE)
        prior=json.loads((ref.EXP/"runs/manifest.json").read_text())
        for key in ("flags","guards","libraries","java","javac","input","region","times"):
            if meta[key]!=prior[key]:
                raise ValueError(key)
        out.mkdir(parents=True,exist_ok=False)
        for fork,order in enumerate(host.ORDERS):
            print("Replay",fork,order,flush=True)
            dest=out/str(fork)
            dest.mkdir()
            with tempfile.TemporaryDirectory(dir=tmp) as directory:
                check=subprocess.check_output([*cmd,"-Dchronon.measure="+order,"Release34",
                        directory,tmp,dest,str(fork),plan(fork),sync.FIXTURE],cwd=tmp,timeout=180,text=True).strip()
                if any(Path(directory).iterdir()) or not check.startswith("RELEASE_OK 12 "):
                    raise ValueError(check)
                meta["runs"].append(dict(fork=fork,order=order,plan=plan(fork),check=check))
        if meta["sources"]!=sources():
            raise ValueError("source changed")
        meta["files"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
