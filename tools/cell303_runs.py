"""Re-use #262 IOWorker hooks without modifying any archived experiment."""
from pathlib import Path
import argparse
import tempfile
from unittest.mock import patch
import blank262_runs as old
from blank262_runs import lab,check

EXP=lab.ROOT/"experiments/303"
POSITION=EXP/"Position.java.in"
MUTATE=EXP/"Mutate.java.in"


def sources():
    return initial()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                     for p in (Path(__file__),POSITION,MUTATE,EXP/"Plan.md")}


initial=old.sources


def build(root):
    text=old.JAVA.read_text(encoding="utf8").replace("Blank","Holes")
    text=text[:text.index("    public static <T> void walk")]+"    "+POSITION.read_text(encoding="utf8")+"\n"+text[text.index("    public static void premain"):]
    for a,b in [
        ("/** A lab-only certificate for a closed writer set. This does not serialize later arrivals. */",
         "/** Original scan order. Recheck the same-worker write generation per negative answer. */"),
        ("int rx,rz,stripe,old,slots,aborted;", """int rx,rz,stripe,old,slots,aborted,count,possible,served,revoked;
        final BitSet occupied=new BitSet(1024);
        final Object worker;
        Object position;"""),
        ("writes=monitored.","worker=w;writes=monitored."),
        ("if(offsets.get(i)!=0)p.slots++;","if(offsets.get(i)!=0){p.slots++;p.occupied.set(i);}"),
        ('if(k==1){mv.visitVarInsn(ALOAD,2);call("bind"', '''if(k==1){
                            Label fallback=new Label();
                            mv.visitVarInsn(ALOAD,0);mv.visitVarInsn(ALOAD,1);
                            for(String field:new String[]{"e","f"}){
                                mv.visitVarInsn(ALOAD,1);mv.visitFieldInsn(GETFIELD,"dcd",field,"I");
                            }
                            call("empty","(Ljava/lang/Object;Ljava/lang/Object;II)Z");
                            mv.visitJumpInsn(IFEQ,fallback);
                            mv.visitInsn(ACONST_NULL);
                            mv.visitMethodInsn(INVOKESTATIC,"java/util/concurrent/CompletableFuture","completedFuture",
                                "(Ljava/lang/Object;)Ljava/util/concurrent/CompletableFuture;",false);
                            mv.visitInsn(ARETURN);
                            mv.visitLabel(fallback);
                            mv.visitFrame(F_SAME,0,null,0,null);
                            mv.visitVarInsn(ALOAD,2);call("bind"''')]:
        check(text.count(a)==1,"missing "+a)
        text=text.replace(a,b)
    target=root/"Holes.java"
    target.write_text(text,encoding="utf8",newline="\n")
    return target


def capture(out,work,seed):
    with tempfile.TemporaryDirectory(dir=lab.ROOT/".local") as tmp:
        src=Path(tmp)
        main=old.CASES.read_text(encoding="utf8").replace("Blank.","Holes.")
        a='inject("between");inject("late");'
        check(main.count(a)==1,"injection")
        (src/"Cases.java").write_text(main.replace(a,a+"\n"+MUTATE.read_text(encoding="utf8")),encoding="utf8")
        runtime=build(src)
        inputs=sources()
        agent=old.base.jar
        def jar(path,folder,extra):
            agent(path,folder,{k:v.replace(b"live.Blank",b"live.Holes") for k,v in extra.items()})
        with patch.object(old,"JAVA",runtime),patch.object(old,"CASES",src/"Cases.java"),patch.object(
                old,"sources",lambda:inputs),patch.object(old.base,"jar",jar):
            old.run(out,work,seed)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("output","work","seed"):p.add_argument(arg,type=Path)
    a=p.parse_args()
    capture(a.output.resolve(),a.work.resolve(),a.seed.resolve())
