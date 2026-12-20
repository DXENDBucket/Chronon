"""Protect only unattended test JVMs. No desktop-wide ClipCursor calls or user settings."""
import atexit
import csv
import hashlib
from functools import cache
from pathlib import Path
import subprocess
import tempfile
import zipfile

JAVA=Path(__file__).parent/"qa_cursor/IsolatedCursor.java"
EXPORT="java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED"
ENTRY="chronon.qa.IsolatedCursor"


@cache
def agent():
    import lab
    work=lab.ROOT/".local"
    work.mkdir(exist_ok=True)
    tmp=tempfile.TemporaryDirectory(prefix="qa-pointer-",dir=work,ignore_cleanup_errors=True)
    atexit.register(tmp.cleanup)
    directory=Path(tmp.name)
    subprocess.run([lab.BIN/"javac","-proc:none","--add-exports",EXPORT,"-d",directory,JAVA],
                   check=True,cwd=directory)
    jar=directory/"cursor.jar"
    with zipfile.ZipFile(jar,"x") as out:
        out.writestr(zipfile.ZipInfo("META-INF/MANIFEST.MF"),
                     f"Manifest-Version: 1.0\r\nPremain-Class: {ENTRY}\r\n\r\n")
        for p in sorted(directory.rglob("*.class")):
            out.writestr(zipfile.ZipInfo(p.relative_to(directory).as_posix()),p.read_bytes())
    return jar


def command(cmd):
    token=" -Xmx2G"
    if cmd.count(token)!=1:
        raise RuntimeError("unknown hidden-client launcher, refusing an unprotected JVM")
    flags=["-javaagent:"+str(agent())]
    if EXPORT not in cmd:flags.insert(0,"--add-exports="+EXPORT)
    return cmd.replace(token," "+subprocess.list2cmdline(flags)+token)


def receipt(folder):
    with (folder/"qa-pointer.csv").open(encoding="ascii",newline="") as stream:
        rows=list(csv.DictReader(stream))
    if not rows or rows[0]!={"event":"guard","value":"1"}:
        raise RuntimeError("no isolated cursor guard")
    return rows


def sources_match(recorded,current):
    """The exact pre-guard client source remains the prefix of live_client.py, through round 275."""
    if recorded==current:return True
    path="tools/live_client.py"
    raw=JAVA.parents[1].joinpath("live_client.py").read_bytes()
    head,marker,_=raw.partition(b"\n\n# Shared launch boundary.")
    legacy="2c0ceb8bc01bea3e6ade13e2671b104a126ef933d4a625d705c6149cb1277819"
    return (bool(marker) and hashlib.sha256(head).hexdigest()==legacy and
            current.get(path)==hashlib.sha256(raw).hexdigest() and recorded.get(path)==legacy and
            {k:v for k,v in recorded.items() if k!=path}=={k:v for k,v in current.items() if k!=path})


def protect(base):
    class GuardedClient(base):
        def __enter__(self):
            self.cmd=command(self.cmd)
            return super().__enter__()

        def __exit__(self,*exc):
            result=super().__exit__(*exc)
            if exc[0] is None:receipt(self.folder)
            return result
    return GuardedClient
