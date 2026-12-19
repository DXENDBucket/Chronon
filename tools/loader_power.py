"""Install a local Chronon Demo 9 with nine independently compiled native modules."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import loader_depot as previous
from loader_depot import lab,base,legacy,check,names,fixture

SRC=legacy.SRC/"power"
JAVA=sorted((SRC/"src").glob("*.java"))
TEST=SRC/"tests/PowerTest.java"
MODS=(*previous.MODS,("07-dynamo","Dynamo","warehouse"),("08-sequencer","Sequencer","dynamo"))
PROPS=previous.PROPS.replace("Copper Warehouse","Copper Grid")


def provider(cls):
    return SRC/f"mods/{cls}.java" if cls in {"Dynamo","Sequencer"} else previous.provider(cls)


def sources():
    return previous.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
        for p in [Path(__file__),*JAVA,TEST,SRC/"live.py",*sorted((SRC/"mods").glob("*.java"))]}


def compile_sources(folder):
    upstream=previous.compile_sources(folder)
    extend=("int[] stock)","int[] stock,int[] power)")
    edits={
        "Access.java":[extend],
        "MappedAccess.java":[extend,('tag.a("stock",stock);','tag.a("stock",stock);\n        tag.a("power",power);')],
        "Adapter.java":[('if(hasLedger) {','Ledger.require(hasLedger==(boolean)call(contains,tag,"power"));\n        if(hasLedger) {'),
            ('arrayIn,tag,"ledger"));','arrayIn,tag,"ledger"),(int[])call(arrayIn,tag,"power"));'),
            ('depot.image());','depot.image(),b.grid.image());')]}
    for name,changes in edits.items():
        path=folder/name
        body=path.read_text(encoding="utf8")
        for old,new in changes:
            check(body.count(old)==1,name+" "+old)
            body=body.replace(old,new)
        path.write_text(body,encoding="utf8",newline="\n")
    return [*JAVA,*(p for p in upstream if p.name not in {file.name for file in JAVA})]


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
        subprocess.run([*api,"-d",root/"test",TEST],check=True)
        subprocess.run([lab.BIN/"java","-cp",os.pathsep.join(map(str,[host,root/"test"])),
                        "chronon.live.PowerTest"],check=True)
        for name,cls,after in MODS:
            subprocess.run([*api,"-d",root/name,provider(cls)],check=True)
            desc=f"api=9\nid={name[3:]}\nprovider=example.{cls}\nafter={after}\n"
            base.jar(home/"mods"/(name+".jar"),root/name,{"META-INF/chronon.properties":desc.encode("ascii")})
    for label,agent in (("live",True),("seed",False)):
        flags=base.flags([j.relative_to(home) for j in jars],host.name,agent)
        (home/(label+".args")).write_text("\n".join('"'+v.replace("\\","/")+'"' for v in flags)+"\n",
                                          encoding="ascii",newline="\n")
    (home/"default.properties").write_text(PROPS,encoding="ascii",newline="\n")
    (home/"build.txt").write_text("\n".join(fixture())+"\n",encoding="ascii",newline="\n")
    shutil.copyfile(SRC/"live.py",home/"live.py")
    (home/"Start Chronon.cmd").write_bytes(b'@echo off\r\ncd /d "%~dp0"\r\npython -S -X utf8 live.py\r\nif errorlevel 1 pause\r\n')
    lock=dict(format=9,version="1.21.1",files=lab.manifest(home),jdk=str(lab.BIN.parent.resolve()))
    shutil.copyfile(lab.HOST/"eula.txt",home/"eula.txt")
    (home/"install.json").write_text(json.dumps(lock,indent=2,sort_keys=True)+"\n",encoding="utf8",newline="\n")
    return lock["files"]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    dest=parser.parse_args().output
    install(dest)
    print(f'python -S -X utf8 "{dest/"live.py"}"')
