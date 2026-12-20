"""Use only local 1.21.1 jars. Exercise the real two strategies including growth then collapse."""
from pathlib import Path
import hashlib,os,subprocess,sys,tempfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools"))
import uniform231_runs as d
import near230_runs as near

lib=Path(sys.argv[1]).resolve()/"lib"
assert lib.is_dir()
access="--add-exports=java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED"
jdk=d.lab.BIN
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)
    cp=str(lib/"*")
    subprocess.run([jdk/"javac","-proc:none",access,"-cp",cp,"-d",tmp,d.EXP/"PackCheck.java",d.JAVA,near.NEAR],check=True)
    (p/"entry").write_text("Premain-Class: chronon.test.PackCheck\n",encoding="ascii")
    subprocess.run([jdk/"jar","cfm","test.jar","entry","chronon"],cwd=p,check=True)
    for mode in ("off","verify","live"):
        run=subprocess.run([jdk/"java","-Xmx160m",access,"-Dnear230="+mode,"-Duniform231="+mode,"-javaagent:test.jar",
            "-cp","test.jar"+os.pathsep+cp,"chronon.test.PackCheck"],cwd=p,stdout=subprocess.PIPE,check=True)
        lines=run.stdout.splitlines()
        data=[s for s in lines if s.startswith(b"OUTPUT ")]
        assert len(data)==54 and any(s.endswith(b"absent") for s in data)
        if mode=="off": baseline=data
        else:
            assert len([s for s in lines if s.startswith(b"NEAR class ")])==6
            assert b"PACK installed "+mode.encode() in lines
            assert baseline==data
        print(mode,len(data),hashlib.sha256(b"\n".join(data)).hexdigest())
