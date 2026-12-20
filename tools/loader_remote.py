"""Install the two-site Demo 12 on an unmodified local Minecraft 1.21.1 runtime."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

import loader_cooperative as prior
from loader_cooperative import lab,base,check,modified

SRC=prior.SRC.parent/"remote"
JAVA=SRC/"src/Relay.java"
TEST=SRC/"tests/RelayTest.java"
GUARD=SRC/"guard.py"
SEED=prior.prior.fixture


def sources():
    return prior.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (Path(__file__),JAVA,TEST,GUARD)}


def fixture():
    yield from SEED()
    yield "fill 516 -61 4 539 -61 10 minecraft:polished_andesite"
    yield "fill 519 -61 7 535 -61 7 minecraft:waxed_copper_block"
    for x in (519,535):
        yield f"setblock {x-1} -60 7 minecraft:barrel[facing=up]"
        yield f"setblock {x} -60 7 minecraft:gold_block"
        yield f"setblock {x+1} -60 7 minecraft:barrel[facing=up]"
    yield "setblock 537 -60 7 minecraft:comparator[facing=west]"
    yield "setblock 538 -60 7 minecraft:redstone_lamp"
    yield "setblock 519 -60 10 minecraft:barrel[facing=up]"
    for i,(kind,n) in enumerate((("iron_pickaxe",1),("iron_axe",1),("waxed_copper_block",32),
                                 ("barrel",8),("gold_block",4),("lever",8),("hopper",8),
                                 ("cobblestone",64),("cobbled_deepslate",64),("coal",64))):
        yield f"item replace block 519 -60 10 container.{i} with minecraft:{kind} {n}"
    yield "gamerule spawnChunkRadius 0"
    yield "forceload remove all"


# The preparation process runs without the agent. Wait for both remote chunks before
# setting any blocks there. The seed removes all temporary tickets before its first save.
REMOTE_PREPARE='''            print("forceload add 512 0 543 15",file=p.stdin,flush=True)
            until=time.monotonic()+120
            while "RELAY_BUILD_READY" not in read():
                require(p.poll() is None and time.monotonic()<until,"remote site not ready")
                print("execute if loaded 519 -60 7 if loaded 535 -60 7 run say RELAY_BUILD_READY",
                      file=p.stdin,flush=True)
                time.sleep(.25)
'''


# Read existing chunks only. A center needs the same entity-ticking condition used
# by ExecuteCommand.isChunkLoaded; also guard the inherited 13x13 footprint.
READS="""    public int available(Object level,Object[] corners,Object center) {
        var w=(aqu)level;
        var pos=(jd)center;
        if(!w.p(pos)) return 0;
        var c=w.l().a(pos.u()>>4,pos.w()>>4);
        if(c==null || c.D()!=aql.d || !w.c(c.f().a())) return 1;
        for(Object point:corners) if(!w.p((jd)point)) return 1;
        return 2;
    }
    public Object peek(Object level,Object address) {
        var p=(jd)address;
        var chunk=((aqu)level).l().a(p.u()>>4,p.w()>>4);
        return chunk==null?null:chunk.G().get(p);
    }
    public String preview(Object level,Object[] corners,Object center,Object in,Object out,Object gold) {
        if(available(level,corners,center)!=2) return "CHUNK";
        var pos=(jd)center;
        if(((aqu)level).l().a(pos.u()>>4,pos.w()>>4).a_(pos).b()!=gold) return "CORE";
        return allowed(peek(level,in)) && allowed(peek(level,out))?"OPEN":"BARREL";
    }
"""


def adapted(files,root):
    # New checkpoint field, same ownership of actual barrels and existing ledgers.
    extend=("int[] power)","int[] power,int[] receipt)")
    access=[extend,("    boolean cable(",'''    int available(Object level,Object[] corners,Object center);
    Object peek(Object level,Object address);
    String preview(Object level,Object[] corners,Object center,Object in,Object out,Object gold);
    boolean cable(''')]
    mapped=[extend,('tag.a("power",power);','tag.a("power",power);\n        tag.a("receipt",receipt);'),
            ("    public String state(",READS+"    public String state("),
            ("""        var world=(dcw)level;
        var p=new jd(x,y,z);
        return world.p(p) && world.a_(p).b()==expected;""",
             """        var chunk=((aqu)level).l().a(x>>4,z>>4);
        return chunk!=null && chunk.a_(new jd(x,y,z)).b()==expected;""")]
    adapter=[
        ('if(hasLedger) {','Ledger.require(hasLedger==(boolean)call(contains,tag,"receipt"));\n        if(hasLedger) {'),
        ('return new Save(ledger,docks,Depot.restore((int[])call(arrayIn,tag,"stock"),ledger,docks));',
         '''var depot=Depot.restore((int[])call(arrayIn,tag,"stock"),ledger,docks);
            depot.receipt.load((int[])call(arrayIn,tag,"receipt"));
            for(int i=0;i<Layout.MAX;i++) {
                var rule=depot.rule(i);
                Ledger.require(Relay.legal(i,rule) && (!Relay.reserved(rule) || docks.dock(i).line()==i));
            }
            return new Save(ledger,docks,depot);'''),
        ("depot.image(),b.grid.image());","depot.image(),b.grid.image(),depot.receipt.image());"),
        ("        var e=object(p.signal);","        var e=direct.peek(level,p.signal);"),
        ("    String state(Port p) {",'''    int available(Port p) { return direct.available(level,p.corners,p.center); }
    String preview(Port p) { return direct.preview(level,p.corners,p.center,p.in,p.out,gold); }
    String state(Port p) {
        if(available(p)!=2) return "CHUNK";''')]
    depot=[("final class Depot {",'''final class Depot {
    final Relay.Receipt receipt=new Relay.Receipt();
    int waiting(int kind) {
        var a=cells.get(key(0,Relay.SLOT));
        var b=cells.get(key(4,Relay.SLOT));
        return (a==null?0:kind==1?a.stone:a.slate)+(b==null?0:kind==1?b.stone:b.slate);
    }''')]
    engine=[
        ('"inspect <port>','"observe <port> <request> | inspect <port>'),
        ("    String link(int p,int id) {",'''    // Preview structure and inventory only. The displayed redstone verdict is from
    // the last wave. Only actual ordered transfers re-read current neighbor signals.
    private final boolean[] powerAtWave=new boolean[Layout.MAX];
    String preview(int p) {
        String s=game.preview(ports[p]);
        return powerAtWave[p] && s.equals("OPEN")?"POWER":s;
    }
    String link(int p,int id) { return link(p,id,false); }
    String link(int p,int id,boolean preview) {'''),
        ("String target=game.state(ports[id]);","String target=preview?preview(id):game.state(ports[id]);"),
        ('''    private String network(int p,int owner) {
        String reach=link(p,owner);
        var r=depot.rule(p);''',
         '''    String network(int p,int owner,boolean read) {
        String reach=link(p,owner,read);
        var r=depot.rule(p);
        if(Relay.reserved(r) && (layout.dock(p).mode()&Layout.OUT)!=0) {
            Ledger.require(Relay.legal(p,r) && p==owner);
            if(trunks.overflow) return "LIMIT";
            if(trunks.network(p)==0) return "CUT";
            return link(p,Relay.anchor(p),read);
        }'''),
        ("String primary=link(p,r.bank());","String primary=link(p,r.bank(),read);"),
        ("primary:link(p,r.other());","primary:link(p,r.other(),read);"),
        ("String state=game.state(ports[index]);","String state=preview(index);"),
        ("state=network(index,d.line());","state=network(index,d.line(),true);"),
        ("state=network(i,id);","state=network(i,id,false);"),
        ("        ports[p]=port;","        ports[p]=port;\n        powerAtWave[p]=state.equals(\"POWER\");"),
        ("            int out=-2,in=-2;","            powerAtWave[i]=state.equals(\"POWER\");\n            int out=-2,in=-2;"),
        ("        depot.route(p,r);",'''        if(!Relay.legal(p,r) || Relay.reserved(r) && p!=layout.dock(p).line())
            return reject(source,p,"RELAY");
        depot.route(p,r);'''),
        ("            layout.route(p,id);",'''            if(Relay.reserved(depot.rule(p)) && p!=id) return reject(c.getSource(),p,"RELAY");
            layout.route(p,id);''')]
    dispatch=[
        ("        return choose(e.depot,r,",'''        if(Relay.reserved(r)) return choose(e.depot,r,true,true,e.plan);
        return choose(e.depot,r,'''),
        ("        if(e.trace) System.out.println",'''        Relay.record(e,time,p,r,choice.bank(),result);
        if(e.trace) System.out.println'''),
        ('''        int next=(d.mode()&Layout.OUT)!=0 && e.game.state(e.ports[p]).equals("OPEN") &&
            e.link(p,d.line()).equals("OPEN") ? select(e,p,r).bank() : -1;''',
         '''        int next=-1;
        if((d.mode()&Layout.OUT)!=0 && e.preview(p).equals("OPEN") &&
                e.network(p,d.line(),true).equals("OPEN")) {
            boolean nativeRule=Relay.reserved(r);
            next=choose(e.depot,r,nativeRule || e.link(p,r.bank(),true).equals("OPEN"),
                nativeRule || e.link(p,r.other(),true).equals("OPEN"),e.plan).bank();
        }''')]
    insight=[
        ("    private long revision;",'''    private long revision;
    private final long[] online=new long[Layout.MAX];'''),
        ("        activity.watch(dock);","        online[p]=-1;\n        activity.watch(dock);"),
        ("        binding[p]=d;",'''        if(verdict.equals("CHUNK")) online[p]=-1;
        else if(online[p]<0) online[p]=time;
        binding[p]=d;'''),
        ("private int inspect(Object source,int p,int request)","private int inspect(Object source,int p,int request,boolean extended)"),
        ('String message="inspect="+p','String message=(extended?"observe=":"inspect=")+p'),
        ('        return engine.answer(source,message+', '''        if(extended) {
            int level=bound?engine.game.available(engine.ports[p]):-1;
            String now=switch(level) { case 0 -> "OFFLINE"; case 1 -> "WAIT"; case 2 -> "LIVE"; default -> "UNBOUND"; };
            String fresh=!bound || binding[p]==null?"UNKNOWN":
                !reported || (level==2)==state[p].equals("CHUNK")?"STALE":"KNOWN";
            message+=" now="+now+" fresh="+fresh+" updating="+(activity.updating()?1:0)+
                " ready="+(level==2 && reported?online[p]:-1)+engine.depot.receipt.fields(engine.depot);
        }
        return engine.answer(source,message+'''),
        ('getInteger(c,"request"))))));','''getInteger(c,"request"),false)))));
        root.then(literal("observe").then(index().then(number("request",1,Integer.MAX_VALUE).executes(c->
            inspect(c.getSource(),getInteger(c,"index"),getInteger(c,"request"),true)))));''')]
    return [*modified(files,root,{"Access.java":access,"MappedAccess.java":mapped,"Adapter.java":adapter,
        "Engine.java":engine,"Depot.java":depot,"Dispatch.java":dispatch,"Insight.java":insight,
        "Activity.java":[("    long joined()", "    boolean updating() { return open; }\n    long joined()")]}),JAVA]


def install(home,extra=None):
    home=home.resolve()
    def build(files,root):
        paths=adapted(files,root)
        return paths if extra is None else extra(paths,root)
    props=prior.prior.PROPS.replace("Factory / Twin Depot","Remote / Twin Relay")
    with patch.multiple(prior.prior,fixture=fixture,PROPS=props):
        prior.install(home,extra=build)
    script=home/"live.py"
    text=script.read_text(encoding="utf8")
    for old,new,n in [('lock["format"]==11','lock["format"]==12',1),("Chronon 11","Chronon 12",2),
                      ("default=25582","default=25583",1),("chronon inspect 0 1","chronon observe 0 1",1),
                      ('            wait("Done (")\n','            wait("Done (")\n'+REMOTE_PREPARE,1),
                      ('def prepare(home,java):',GUARD.read_text(encoding="utf8")+'\n\ndef prepare(home,java):',1),
                      ('require("All dimensions are saved" in raw','require(not server_error(raw,home) and "All dimensions are saved" in raw',1),
                      ('"not loaded","/ERROR]","<--[HERE]"','"not loaded","<--[HERE]"',1),
                      ('require(rc==0 and "All dimensions are saved"','require(rc==0 and not server_error(log,HOME) and "All dimensions are saved"',1),
                      ('("/ERROR]", "Failed to save"','("Failed to save"',1)]:
        check(text.count(old)==n,"launch "+old)
        text=text.replace(old,new)
    script.write_text(text,encoding="utf8",newline="\n")
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        host=home/"chronon.jar"
        cp=os.pathsep.join(map(str,[host,tmp,home/"lib/*"]))
        subprocess.run([lab.BIN/"javac","-proc:none","--release","21","-cp",cp,"-d",tmp,TEST],check=True)
        subprocess.run([lab.BIN/"java","-cp",cp,"chronon.live.RelayTest"],check=True)
    path=home/"install.json"
    lock=json.loads(path.read_text(encoding="utf8"))
    lock["format"]=12
    for name in ("live.py","build.txt","default.properties"):
        lock["files"][name]=lab.digest(home/name)
    path.write_text(json.dumps(lock,indent=2,sort_keys=True)+"\n",encoding="utf8",newline="\n")
    return lock["files"]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    dest=parser.parse_args().output
    install(dest)
    print(f'python -S -X utf8 "{dest/"live.py"}"')
