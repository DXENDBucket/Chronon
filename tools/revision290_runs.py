"""Full dual-client trace with a second construction and balanced fast returns."""
from pathlib import Path
import shutil
from unittest.mock import patch
import empty287_runs as old
from lap285_runs import base,lab,live,pointer,modified,trial

EXP=lab.ROOT/"experiments/290"
JAVA=EXP/"Revision.java"
JOBS=["0BM","1BM"]


def sources():
    return old.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (Path(__file__),JAVA,EXP/"Plan.md")}


def route(paths,root):
    return modified(old.instrument(paths,root),root,{
        "Pace.java":[("        if(islands==1",'''        if(index>=512){
            int slot=(sent-57)%32;
            if(slot>=16)x=10+512*((1+(slot>=24?4:0)+(slot%4))%8);
        }
        if(islands==1''')],
        "Use.java":[("stone_bricks 7","stone_bricks 14"),('("equipped",0,7,','("equipped",0,14,'),
                    ("z!=3","(z!=3 && z!=4)"),('Visit.event("placed"', '''Visit.event("face",x>>4,z,count,0);
        Visit.event("placed"''')] })


def instrument(paths,root):
    return [*modified(route(paths,root),root,{"Visit.java":[
        ("Lap.setup(vm);","Lap.setup(vm);Revision.setup(vm);")]}),JAVA]


def editor(lean,src,y):
    src=lean(src,y,False)
    for a,b in [
        ("boolean[] used=new boolean", "int[] used=new int"),
        ("if(x<=0 || used[x/32])return;","if(x<=0 || used[x/32]>=2)return;"),
        ("used[x/32]=true;","int z=3+used[x/32]++;"),
        ("newInstance(x*16+11,-61,3)","newInstance(x*16+11,-61,z)"),
        ("newInstance(x*16+11.5,-60.0,3.5)","newInstance(x*16+11.5,-60.0,z+.5)"),
        ('actions.println(x+","','actions.println(x+","+z+","'),
        ("x,began,call,end,px,result","x,z,began,call,end,px,result"),
        ("static PrintWriter actions;",'''static PrintWriter actions,view;
    static void inspect(int x,Object chunk) {
        if(x==0)return;
        try{
            int mask=0;
            for(int z=3;z<=4;z++){
                Object state=Layer.read.invoke(chunk,Layer.xyz.newInstance(x*16+11,-60,z));
                String key=state.toString();
                if(key.equals("Block{minecraft:stone_bricks}"))mask|=1<<(z-3);
                else if(!key.equals("Block{minecraft:air}"))throw new IllegalStateException(key);
            }
            view.println(x+","+epoch()+","+mask);
        }catch(ReflectiveOperationException e){throw new IllegalStateException(e);}
    }'''),
        ("actions=new PrintWriter(",'''view=new PrintWriter(new FileWriter(arg+".view"),true);
        view.println("x,epoch,mask");
        actions=new PrintWriter('''),
        ("Layer.verify(x,chunk);place(x);","Layer.verify(x,chunk);inspect(x,chunk);place(x);")]:
        base.check(src.count(a)==1,"client anchor "+a)
        src=src.replace(a,b)
    return src


def capture(home,out,j,port,args,flags=()):
    lean=live.lean
    with patch.object(live,"lean",lambda src,y,_:editor(lean,src,y)):
        info=trial(home,out,j,port,args,False,flags)
    shutil.copyfile(home/"receive.csv.view",out/(j+"-view.csv"))
    if j[0] not in "01":return info
    # #270 and #277 already save one complete stopped world each.
    base.check((home.parent.parent/"stopped"/j/"world/level.dat").is_file(),"stopped")
    return info


def sample(home,out,j,port,args):
    info=capture(home,out,j,port,args,("-Dcircuit287="+str(old.active(j)).lower(),))
    base.record(home,out,j,"revisions")
    return info


if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
