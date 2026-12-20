"""Resolve all instrumented client methods without launching a client or reading player data."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch
import contact275_runs as r
import place266_runs as use


def verify(mc,jar,meta,edits=None):
    libs=[mc/"libraries"/item["downloads"]["artifact"]["path"]
          for item in json.loads(meta.read_text(encoding="utf8"))["libraries"]]
    libs=[f for f in libs if f.is_file() and "natives" not in f.name]
    with tempfile.TemporaryDirectory(dir=r.lab.ROOT/".local") as folder:
        work=Path(folder)
        class Captured(Exception):pass
        def capture(*args):
            r.attach(work,r.v.client_agent,edits)
            raise Captured()
        with patch.object(use.d,"sample",capture):
            try:use.sample(work,None,None,None,None)
            except Captured:pass
        (work/"Check.java").write_text("""
class Check {
    public static void main(String[] args)throws Exception{
        for(String name:args){
            Class.forName(name,false,Check.class.getClassLoader()).getDeclaredMethods();
            System.out.println("verified "+name);
        }
    }
}""",encoding="ascii")
        subprocess.run([r.lab.BIN/"java","--add-exports="+r.v.build.EXPORT,"-javaagent:receive.jar=check.csv",
            "-cp",os.pathsep.join(map(str,[jar,*libs])),"Check.java","geb","fzg","dca","vt","fzb"],
            cwd=work,check=True)


if __name__=="__main__":
    home=Path.home()
    lib=home/".gradle/caches/neoformruntime/artifacts"
    verify(home/"Desktop/.minecraft",lib/"minecraft_1.21.1_client.jar",lib/"minecraft_1.21.1_version_manifest.json")
