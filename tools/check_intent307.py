"""Exercise the actual injected visit driver without a Minecraft process."""
from pathlib import Path
import csv
import subprocess
import tempfile

from first307_runs import TEMPLATE,lab
from revision290_report import check

MAIN="""import java.io.*;
public class Trigger {
    TEMPLATE
    public static void main(String[] args) throws Exception {
        var file=new BufferedReader(new InputStreamReader(System.in));
        String line;
        int id=0;
        var out=new PrintWriter(System.out);
        while((line=file.readLine())!=null) {
            String[] t=line.split(",");
            if(t[0].equals("reset")){
                Intent.site=-1;
                Intent.visit=Intent.attempt=Intent.serial=0;
            }else if(t[0].equals("move")){
                Intent.moved(++id,Double.parseDouble(t[1]));
            }else if(t[0].equals("replace")){
                out.println(Intent.visit+","+Intent.decide(Integer.parseInt(t[1])));
            }else throw new AssertionError();
        }
        out.flush();
    }
}
"""


def cases():
    events=[]
    expected=[]
    def move(c):events.append(f"move,{c*16+10.5}")
    def frame(c,i,z):
        events.append(f"replace,{c}")
        expected.append(f"{i},{z}")
    for j in ("repeat","4BM","3BM"):
        events.append("reset")
        move(0)
        frames=lab.ROOT/"experiments/306/replay.csv"
        with frames.open(encoding="ascii") as raw:
            rows=[r for r in csv.DictReader(raw) if r["job"]==j and int(r["accepted"])]
        for visit in range(1,25):
            x=visit%8*32
            move(x)
            move(x)
            for r in rows:
                if int(r["visit"])==visit:
                    check(int(r["location"])==x,"visit route")
                    frame(int(r["x"]),visit,int(r["one"]))
                    move(x)
                    frame(int(r["x"]),visit,0)
    events.append("reset")
    move(32)
    frame(32,1,3)
    move(64)
    frame(32,2,0)
    frame(64,2,3)
    move(64)
    frame(64,2,0)
    return events,expected


def verify():
    events,expected=cases()
    with tempfile.TemporaryDirectory(dir=lab.ROOT/".local") as tmp:
        src=Path(tmp)/"Trigger.java"
        src.write_text(MAIN.replace("TEMPLATE",TEMPLATE.read_text(encoding="utf8")),encoding="utf8")
        p=subprocess.run([lab.BIN/"java","-Dfile.encoding=UTF-8",src],cwd=tmp,input="\n".join(events)+"\n",
                         text=True,stdout=subprocess.PIPE,check=True)
        check(p.stdout.splitlines()==expected,"driver changed order")
    print("actual 307 driver",len(expected),"replacements verified")


if __name__=="__main__":verify()
