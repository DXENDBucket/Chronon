"""Install a local Chronon Demo 8 with seven independently compiled native modules."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from unittest.mock import patch

import loader_network as previous
from loader_network import lab,base,legacy,check,names

SRC=legacy.SRC/"depot"
JAVA=sorted((SRC/"src").glob("*.java"))
TEST=SRC/"tests/DepotTest.java"
MODS=(*previous.MODS,("06-warehouse","Warehouse","cable"))
PROPS=previous.PROPS.replace("Copper Network","Copper Warehouse")
fixture=previous.fixture


def provider(cls):
    return SRC/"mods/Warehouse.java" if cls=="Warehouse" else previous.provider(cls)


def sources():
    return previous.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
        for p in [Path(__file__),*JAVA,TEST,SRC/"live.py",SRC/"mods/Warehouse.java"]}


def compile_sources(folder):
    # Keep the checked 202 mapping and code for every actual barrel transaction.
    def emit(file,changes):
        source=file.read_text(encoding="utf8")
        for old,new in changes:
            check(source.count(old)==1,"depot "+file.name+" "+old)
            source=source.replace(old,new)
        path=folder/file.name
        path.write_text(source,encoding="utf8",newline="\n")
        return path

    extend=("int[] ledger,int[] docks)","int[] ledger,int[] docks,int[] stock)")
    interface=emit(previous.ACCESS,[extend])
    mapped=emit(previous.MAPPED,[extend,('tag.@putIntArray@("docks",docks);',
        'tag.@putIntArray@("docks",docks);\n        tag.@putIntArray@("stock",stock);')])
    with patch.multiple(previous,ACCESS=interface,MAPPED=mapped):
        upstream=previous.compile_sources(folder)
    adapter=folder/"Adapter.java"
    emit(adapter,[
        ("chronon:network","chronon:depot"),
        ("record Save(Ledger ledger,Layout layout)","record Save(Ledger ledger,Layout layout,Depot depot)"),
        ("""        if(hasLedger) return new Save(Ledger.restore((int[])call(arrayIn,tag,"ledger")),
                                       Layout.restore((int[])call(arrayIn,tag,"docks")));""",
         """        Ledger.require(hasLedger==(boolean)call(contains,tag,"stock"));
        if(hasLedger) {
            var ledger=Ledger.restore((int[])call(arrayIn,tag,"ledger"));
            var docks=Layout.restore((int[])call(arrayIn,tag,"docks"));
            return new Save(ledger,docks,Depot.restore((int[])call(arrayIn,tag,"stock"),ledger,docks));
        }"""),
        ("return new Save(new Ledger(),layout);","return new Save(new Ledger(),layout,new Depot());"),
        ("void publish(Ledger b,Layout layout)","void publish(Ledger b,Layout layout,Depot depot)"),
        ("b.image(),layout.image());","b.image(),layout.image(),depot.image());"),
        ("int kind=b.next(id);","""int result=release(p,b.next(id));
        if(result>0) b.give(id,result);
        return result;
    }
    int release(Port p,int kind) {"""),
        ("            b.give(id,kind);\n","")])
    ledger=emit(previous.SRC/"src/Ledger.java",[("    int records()",
        "    long completed(int kind) { return totals[kind+2]; }\n    int records()")])
    keep={"Agent.java","Adapter.java","Layout.java","Trunks.java","MappedAccess.java"}
    return [*JAVA,ledger,interface,*(p for p in upstream if p.name in keep)]


def install(home,extra=None):
    home=home.resolve()
    check(not home.exists(),"choose an unused installation folder")
    check("eula=true" in (lab.HOST/"eula.txt").read_text().splitlines(),"use your accepted test host")
    ref=json.loads((lab.ROOT/"experiments/162/runs/manifest.json").read_text())
    check(lab.digest(base.BUNDLE)==ref["bundle"] and lab.digest(base.MAPPINGS)==ref["mappings"],"game inputs")
    version=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True)
    check('version "21' in version,"JDK 21")
    home.mkdir(parents=True)
    (home/"lib").mkdir()
    (home/"mods").mkdir()
    jars=base.unpack(home/"lib")
    check([lab.digest(j) for j in jars]==ref["libraries"],"library order")
    host=home/"chronon.jar"
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        root=Path(tmp)
        paths=compile_sources(root)
        if extra is not None: paths=extra(paths,root)
        compiler=[lab.BIN/"javac","-proc:none","-encoding","UTF-8"]
        subprocess.run([*compiler,"--add-exports",base.EXPORT,"-cp",os.pathsep.join(map(str,jars)),
                        "-d",root/"classes",*paths],check=True)
        base.jar(host,root/"classes",{"META-INF/MANIFEST.MF":
            b"Manifest-Version: 1.0\r\nPremain-Class: chronon.live.Agent\r\n\r\n","live.properties":names()})
        api=[*compiler,"--release","21","-cp",host]
        subprocess.run([*api,"-d",root/"test",previous.TEST,TEST],check=True)
        subprocess.run([lab.BIN/"java","-cp",os.pathsep.join(map(str,[host,root/"test"])),
                        "chronon.live.LedgerTest"],check=True)
        subprocess.run([lab.BIN/"java","-cp",os.pathsep.join(map(str,[host,root/"test"])),
                        "chronon.live.DepotTest"],check=True)
        for name,cls,after in MODS:
            subprocess.run([*api,"-d",root/name,provider(cls)],check=True)
            desc=f"api=8\nid={name[3:]}\nprovider=example.{cls}\nafter={after}\n"
            base.jar(home/"mods"/(name+".jar"),root/name,{"META-INF/chronon.properties":desc.encode("ascii")})
    for label,agent in (("live",True),("seed",False)):
        flags=base.flags([j.relative_to(home) for j in jars],host.name,agent)
        (home/(label+".args")).write_text("\n".join('"'+v.replace("\\","/")+'"' for v in flags)+"\n",
                                          encoding="ascii",newline="\n")
    (home/"default.properties").write_text(PROPS,encoding="ascii",newline="\n")
    (home/"build.txt").write_text("\n".join(fixture())+"\n",encoding="ascii",newline="\n")
    shutil.copyfile(SRC/"live.py",home/"live.py")
    (home/"Start Chronon.cmd").write_bytes(b'@echo off\r\ncd /d "%~dp0"\r\npython -S -X utf8 live.py\r\nif errorlevel 1 pause\r\n')
    lock=dict(format=8,version="1.21.1",files=lab.manifest(home),jdk=str(lab.BIN.parent.resolve()))
    shutil.copyfile(lab.HOST/"eula.txt",home/"eula.txt")
    (home/"install.json").write_text(json.dumps(lock,indent=2,sort_keys=True)+"\n",encoding="utf8",newline="\n")
    return lock["files"]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    dest=parser.parse_args().output
    install(dest)
    print(f'python -S -X utf8 "{dest/"live.py"}"')
