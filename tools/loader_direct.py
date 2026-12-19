"""Build Demo 6 with pinned direct calls on the normal production path."""
from pathlib import Path
import argparse
import tempfile
from unittest.mock import patch

import loader_buildable as base
import direct186_runs as mapping
from loader_buildable import lab,check

SRC=lab.ROOT/"chronon-loader/direct"
ACCESS=SRC/"Access.java"
MAPPED=SRC/"MappedAccess.java.in"


def sources():
    return base.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (Path(__file__),Path(mapping.__file__),ACCESS,MAPPED)}


def compile_sources(folder):
    # Do not fork the recipe, gate, routing, release or post-write logic.
    original,=[p for p in base.JAVA if p.name=="Adapter.java"]
    text=original.read_text(encoding="utf8")
    def replace(start,end,body):
        nonlocal text
        check(text.count(start)==1 and text.count(end)==1,"adapter "+start)
        left=text.index(start)
        right=text.index(end,left+len(start))
        text=text[:left]+body+text[right:]
    replace("    long time()","    int players()", """    private final Access direct=Access.create();
    long time() { check(); return direct.time(level); }
""")
    replace("return (CommandDispatcher<Object>)","    record Save",
            "return (CommandDispatcher<Object>)direct.dispatcher(server);\n    }\n\n")
    replace("        Object tag=make(tagConstructor);","    Port bind(",
            "        direct.publish(storage,resource,b.image(),layout.image());\n    }\n")
    replace("    String state(Port","    int signal(","""    String state(Port p) {
        return direct.state(level,p.corners,p.center,p.in,p.out,gold);
    }
    private Object object(Object p) { return direct.resolve(level,p); }
""")
    replace("    private int count(","    // No inventory", """    private int count(Object box,int slot,Object expected) {
        return direct.count(box,slot,expected);
    }
    private boolean allowed(Object box) { return direct.allowed(box); }

""")
    replace("        call(write,","        Ledger.require(object(",
            "        direct.write(box,slot,kind,value);\n")
    replace("        if (fast &&","        return status;", """        if(fast && direct.vacant(box)) return 0;
        int status=0;
        for(int i=0;i<27;i++) {
            int slot=direct.ingredient(box,i,raw);
            if(slot==0) continue;
            int kind=slot&3;
            if(!b.accepts(id,kind)) { status=-3; continue; }
            if((slot>>>2)==0) continue;
            change(p.in,box,i,raw[kind],(slot>>>2)-1);
            b.take(id,kind);
            return kind;
        }
""")
    adapter=folder/original.name
    adapter.write_text(text,encoding="utf8",newline="\n")
    mapped=folder/"MappedAccess.java"
    keys=dict(s.split("=",1) for s in base.names().decode("ascii").splitlines())
    mapped.write_text(mapping.generate(MAPPED.read_text(encoding="utf8"),keys),encoding="utf8",newline="\n")
    return [adapter if p==original else p for p in base.JAVA]+[ACCESS,mapped]


def install(home):
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        with patch.object(base,"JAVA",compile_sources(Path(tmp))):
            return base.install(home)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    install(args.output)
    print(f'python -S -X utf8 "{args.output/"live.py"}"')
