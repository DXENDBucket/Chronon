"""Install the two-bank Demo 10 in a fresh, local-only Minecraft 1.21.1 directory."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile
from unittest.mock import patch

import loader_power as power
from loader_power import base,lab,check,fixture as workshop
from bound192_runs import modified

SRC=power.SRC.parent/"factory"
JAVA=SRC/"src/Dispatch.java"
TEST=SRC/"tests/DispatchTest.java"
MODS=(*power.MODS,("10-splitter","Splitter","sequencer"),("09-collector","Collector","warehouse,splitter"))
PROPS=power.PROPS.replace("Copper Grid","Factory / Twin Depot")


def sources():
    return power.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
        for p in [Path(__file__),Path(__file__).with_name("bound192_runs.py"),JAVA,TEST,*sorted((SRC/"mods").glob("*.java"))]}


def fixture():
    yield from workshop()
    yield "forceload add 16 0 31 15"
    yield "fill 13 -61 2 29 -61 12 minecraft:polished_andesite"
    yield "fill 8 -61 7 23 -61 7 minecraft:waxed_copper_block"
    for z in (6,8):
        yield f"fill 11 -61 {z} 20 -61 {z} minecraft:waxed_cut_copper"
        for x in (12,19):
            yield f"setblock {x} -60 {z} minecraft:stone_brick_wall"
            yield f"setblock {x} -59 {z} minecraft:lantern"
    for x,item in enumerate(("barrel[facing=up]","gold_block","barrel[facing=up]",
                             "comparator[facing=west]","redstone_lamp"),22):
        yield f"setblock {x} -60 7 minecraft:{item}"
    yield "setblock 23 -59 7 minecraft:lever[face=floor,powered=false]"
    for x,z,lines in ((22,8,("EAST / 4","Rock & fuel","Copper trunk","West to 0")),
                      (24,8,("EAST / 4","Bricks out","Expand east","/chronon help")),
                      (14,8,("TWIN DEPOT","/chronon","split 0 0 4 7 8","dispatch 0")),
                      (17,8,("PICKUP","/chronon","collect","2 0 4 7 all"))):
        messages=",".join("'"+json.dumps(dict(text=line))+"'" for line in lines)
        yield f"setblock {x} -60 {z} minecraft:birch_sign[rotation=8]"+"{front_text:{messages:["+messages+"]}}"
    # A renewable source. The water falls into a recess before it touches the lava.
    yield "fill 20 -61 10 26 -60 12 minecraft:stone_bricks"
    yield "fill 21 -60 11 24 -60 11 minecraft:air"
    yield "setblock 22 -61 11 minecraft:air"
    yield "setblock 23 -60 11 minecraft:cobblestone"
    yield "setblock 21 -60 11 minecraft:water"
    yield "setblock 24 -60 11 minecraft:lava"
    yield "setblock 23 -61 10 minecraft:chiseled_stone_bricks"
    yield "setblock 23 -60 10 minecraft:chiseled_stone_bricks"
    yield "setblock 28 -60 7 minecraft:barrel[facing=up]"
    for i,(item,n) in enumerate((("stone_pickaxe",1),("stone_pickaxe",1),("oak_log",32),("oak_sapling",8),
                                ("furnace",4),("dirt",32),("charcoal",8),("barrel",16),("gold_block",8),
                                ("waxed_copper_block",64),("lever",8),("hopper",8))):
        yield f"item replace block 28 -60 7 container.{i} with minecraft:{item} {n}"


def adapted(files,root):
    # Compile new dispatch hooks into a temporary copy. Old releases, their source hashes,
    # physical inventory access, power/recipe transitions and ordered callbacks stay intact.
    module=[("API 9.","API 10."),("    interface Plan {","""    // Nonnegative eligible stock, -1 unavailable. Pick 0 none, 1 first or 2 second.
    interface Pick { int pick(int first,int second); }
    interface Plan {
        void splitter(Pick callback);
        void collector(Pick callback);""")]
    registry=[("Format 9","Format 10"),('!"9".equals','!"10".equals'),
        ("Module.Recipe recipe) {}","Module.Recipe recipe,Module.Pick splitter,Module.Pick collector) {}"),
        ("    private Module.Recipe recipe;","""    private Module.Recipe recipe;
    private Module.Pick splitter,collector;
    public void splitter(Module.Pick callback) {
        open();
        if(recipe==null || splitter!=null) throw new IllegalStateException("splitter");
        splitter=Objects.requireNonNull(callback);
    }
    public void collector(Module.Pick callback) {
        open();
        if(splitter==null || collector!=null) throw new IllegalStateException("collector");
        collector=Objects.requireNonNull(callback);
    }"""),
        ("registry.cells.size()!=4","registry.cells.size()!=5 || registry.collector==null"),
        ("registry.source,registry.recipe);","registry.source,registry.recipe,registry.splitter,registry.collector);")]
    depot=[("MAGIC=0x43480803","MAGIC=0x43480A03"),("int capacity,int filter) {","""int capacity,int filter,int other) {
        Rule(int bank,int slot,int capacity,int filter) { this(bank,slot,capacity,filter,-1); }
        Rule at(int target) { return new Rule(target,slot,capacity,filter); }"""),
        ("        Rule {","""        Rule {
            require(other>=-1 && other<Layout.MAX && bank!=other);"""),
        ("    int count(Rule r) {","""    int score(Rule r) {
        var c=at(r);
        if(!r.ship()) {
            if(c==null) return size()<SLOTS?0:-1;
            return c.cap==r.capacity && c.count()<c.cap?c.count():-1;
        }
        if(c==null) return -1;
        int n=r.filter==0?c.count():r.filter==1?c.stone:c.slate;
        return n==0?-1:n;
    }
    int count(Rule r) {
        if(r.other>=0) return count(r.at(r.bank))+count(r.at(r.other));"""),
        ("12+5*(n+cells.size())","12+6*n+5*cells.size()"),("v[i++]=r.filter;","v[i++]=r.filter; v[i++]=r.other;"),
        ("12+5*(v[1]+v[2])","12+6*v[1]+5*v[2]"),
        ("new Rule(v[i++],v[i++],v[i++],v[i++])","new Rule(v[i++],v[i++],v[i++],v[i++],v[i++])")]
    engine=[("private "+key,key) for key in ("final Adapter game","final Registry.Rules plan","final Adapter.Port[] ports",
        "final Layout layout","final Ledger b;","final Depot depot;","final Trunks trunks","final boolean trace",
        "String link(","int output(","int answer(","int reject(","int set(","static LiteralArgumentBuilder<Object> literal(",
        "static RequiredArgumentBuilder<Object,Integer> number(","static RequiredArgumentBuilder<Object,Integer> index(",
        "static RequiredArgumentBuilder<Object,Integer> bank(","static RequiredArgumentBuilder<Object,Integer> slot(")]
    engine.extend([
        ("return link(p,r.bank());","""String primary=link(p,r.bank());
        return !Dispatch.dual(r) || primary.equals("OPEN")?primary:link(p,r.other());"""),
        ('return r==null?"direct"', 'if(Dispatch.dual(r)) return Dispatch.status(this,p);\n        return r==null?"direct"'),
        ('return answer(source,"outlet="','if(Dispatch.dual(r)) return Dispatch.query(this,source,p);\n        return answer(source,"outlet="'),
        ('"store <port>', '"split P A B S cap | collect P A B S all/stone/slate | dispatch P | "+\n            "store <port>'),
        ("        warehouse(root);","        Dispatch.commands(root,this);\n        warehouse(root);"),
        ("out=(allow&Layout.OUT)!=0?output(port,id,rule):0;","""out=(allow&Layout.OUT)==0?0:Dispatch.dual(rule)
                            ?Dispatch.attempt(this,time,i,id,rule):output(port,id,rule);""")])
    return [*modified(files,root,{"Module.java":module,"Registry.java":registry,
                                 "Depot.java":depot,"Engine.java":engine}),JAVA]


def verify(home):
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        host=home/"chronon.jar"
        subprocess.run([lab.BIN/"javac","-proc:none","--release","21","-encoding","UTF-8",
                        "-cp",host,"-d",tmp,TEST],check=True)
        cp=os.pathsep.join(map(str,[host,tmp,home/"lib/*"]))
        command=[lab.BIN/"java","-cp",cp,"chronon.live.DispatchTest"]
        subprocess.run(command,cwd=home,check=True)
        # Resolve real jar descriptors in a throwaway directory before provider initialization.
        mods=Path(tmp)/"mods"
        mods.mkdir()
        for path in (home/"mods").glob("*.jar"):
            if path.name!="10-splitter.jar": shutil.copyfile(path,mods/path.name)
        def reject(reason):
            result=subprocess.run([*command,"reject"],cwd=tmp,capture_output=True,text=True,encoding="utf8")
            check(result.returncode!=0 and reason in result.stderr and "LIVE module=" not in result.stdout,reason)
        reject("missing dependency collector")
        for change,reason in (("after=collector","module cycle"),("id=kiln","bad module id kiln"),("api=9","module API")):
            fields=dict(api="10",id="splitter",provider="example.Splitter",after="sequencer")
            name,value=change.split("=")
            fields[name]=value
            with zipfile.ZipFile(mods/"10-splitter.jar","w") as archive:
                archive.writestr("META-INF/chronon.properties","".join(f"{k}={v}\n" for k,v in fields.items()))
            reject(reason)
        print("DISPATCH rejected missing, cyclic, duplicate and wrong-API module descriptors")


def install(home,extra=None):
    home=home.resolve()
    upstream=power.provider
    def provider(cls):
        return SRC/f"mods/{cls}.java" if cls in ("Splitter","Collector") else upstream(cls)
    def build(files,root):
        inputs=adapted(files,root)
        return inputs if extra is None else extra(inputs,root)
    package=base.jar
    def jar(path,classes,resources):
        key="META-INF/chronon.properties"
        if key in resources:
            check(resources[key].startswith(b"api=9\n"),"unexpected provider format")
            resources={key:resources[key].replace(b"api=9\n",b"api=10\n",1)}
        package(path,classes,resources)
    with patch.multiple(power,MODS=MODS,PROPS=PROPS,provider=provider,fixture=fixture), patch.object(base,"jar",jar):
        power.install(home,extra=build)
    script=home/"live.py"
    body=script.read_text(encoding="utf8")
    for old,new,n in [('lock["format"]==9','lock["format"]==10',1),("Chronon 9","Chronon 10",2),
                      ("default=25580","default=25581",1),("chronon panel  |","chronon dispatch 0  |  chronon panel  |",1)]:
        check(body.count(old)==n,"launch "+old)
        body=body.replace(old,new)
    script.write_text(body,encoding="utf8",newline="\n")
    verify(home)
    path=home/"install.json"
    lock=json.loads(path.read_text(encoding="utf8"))
    lock["format"]=10
    lock["files"]["live.py"]=lab.digest(script)
    path.write_text(json.dumps(lock,indent=2,sort_keys=True)+"\n",encoding="utf8",newline="\n")
    return lock["files"]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    dest=parser.parse_args().output
    install(dest)
    print(f'python -S -X utf8 "{dest/"live.py"}"')
