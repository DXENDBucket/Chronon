"""Find the actual dependency and submission boundary of cancelled tasks in #236."""
from pathlib import Path
from unittest.mock import patch
import life236_runs as prev
from life236_runs import base,lab,modified

EXP=lab.ROOT/"experiments/241"
JAVA=EXP/"Dependency.java"
JOBS=["0RM","0HM","1RM"]


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (JAVA,EXP/"Plan.md",Path(__file__))}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{"Life.java":[
        ('row("state",null,t.id,op,status(f));','''row("state",null,t.id,op,status(f));
            if(op==3) Dependency.returned(t,f);'''),
        ('        step=index+1;','        Dependency.boundary();\n        step=index+1;'),
        ('                        super.visitCode();','''                        super.visitCode();
                        if(k.equals("aqb.c(Lapy;)V") || k.equals("aqb.a(Lapy;)V")) {
                            get("apy",1); mv.visitInsn(method.equals("c")?ICONST_1:ICONST_2);
                            mv.visitMethodInsn(INVOKESTATIC,"chronon/live/Dependency","dispatch","("+OBJ+"I)V",false);
                            sites.incrementAndGet();
                        }'''),
        ('                        if(all) {get("apy",0);','''                        if(k.equals("apy.a(Ldvz;ZLaqn;)Z") && owner.equals("java/util/List") && method.equals("add")) {
                            get("apy",0); get("aqn",3); load(1);
                            mv.visitMethodInsn(INVOKEVIRTUAL,"dvz","b","()I",false);
                            load(7);
                            mv.visitMethodInsn(INVOKESTATIC,"chronon/live/Dependency","add","("+OBJ+OBJ+"I"+CF+")V",false);
                            sites.incrementAndGet();
                        }
                        if(all) {get("apy",0);''')
    ]}),JAVA]


def sample(home,out,j,port,args):
    runtime=base.online.client.runtime
    def bounded(*params):
        cmd,info=runtime(*params)
        base.check(cmd.count("-Xmx2G")==1,"client VM")
        return cmd.replace("-Xmx2G","-Xmx2G -Dsun.net.client.defaultReadTimeout=8000 "
                           "-Dsun.net.client.defaultConnectTimeout=8000"),info
    with patch.object(base.online.client,"runtime",bounded):
        return prev.sample(home,out,j,port,args)


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
