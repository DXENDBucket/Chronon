"""Add a single outstanding, ordered in-game ping. No dependency from gameplay to the marker."""
from pathlib import Path
from unittest.mock import patch
import host311
import progress310_slow
import progress310_runs as prev
from progress310_runs import base,lab,modified,pointer,gate,detailed,slow

EXP=lab.ROOT/"experiments/311"
JAVA=[EXP/f for f in ("ReceiptProbe.java","Marker.java")]
JOBS="0BM 1BM 9BM 8BM".split()


def sources():
    return prev.sources()|progress310_slow.extra()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (*JAVA,Path(host311.__file__),Path(__file__),EXP/"Plan.md")}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{
       "Dispatch.java":[("static State extra;","static State extra;static int traveller=-1;"),
           ("Float.floatToRawIntBits(rate),k);",'''Float.floatToRawIntBits(rate),k);
        if(k==0 && x>0)traveller=v.id;
        if(k==1 && v.id==traveller)Marker.finish(v.id);''')],
       "Frontier.java":[('Visit.event("frontier"','Marker.read(sender);\n        Visit.event("frontier"')],
       "Echo.java":[('mv.visitMethodInsn(INVOKESTATIC,SELF,"reply","(I)V",false);',
            '''mv.visitMethodInsn(INVOKESTATIC,SELF,"reply","(I)V",false);
                            mv.visitVarInsn(ALOAD,0);mv.visitVarInsn(ALOAD,1);
                            mv.visitMethodInsn(INVOKEVIRTUAL,"aad","b","()I",false);
                            mv.visitMethodInsn(INVOKESTATIC,"chronon/live/Marker","reply","(Ljava/lang/Object;I)V",false);''')]
    }),*JAVA]


def sample(home,out,j,port,args):
    original=progress310_slow.client
    def edit(src,key):
        src=original(src,key)
        a='if(kind.equals("agk")'
        base.check(src.count(a)==1,"marker anchor")
        return src.replace(a,'''if(kind.equals("aad"))try {
                int token=(int)packet.getClass().getMethod("b").invoke(packet);
                if((token&0xff000000)==0x63000000){
                    if(Thread.currentThread()!=Transit.game)throw new IllegalStateException("not game thread");
                    mark("marked",site,token-0x63000000);
                }
            }catch(ReflectiveOperationException e){throw new IllegalStateException(e);}
            if(kind.equals("agk")''')
    with patch.object(prev,"client",edit),host311.observe(base,home):
        info=prev.sample(home,out,j,port,args)
    base.record(home,out,j,"machine")
    return info


if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
