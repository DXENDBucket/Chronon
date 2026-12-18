"""Keep comparator invalidations in place while storing only an observable count until a real publication."""
import argparse
import shutil
from pathlib import Path
from unittest.mock import patch

import shared139_runs as old
from shared139_runs import b,lab,check
from batch107_runs import ref

EXP=lab.ROOT/"experiments/146"
BASE=old.build
SOURCE=old.sources


def sources():
    return SOURCE()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (Path(__file__),EXP/"Overlay.java.inc",EXP/"Read.java.inc")}


def build(root):
    tmp=root/"extra"
    tmp.mkdir()
    for name in ("First.java","Second.java"):
        shutil.copyfile(old.EXP/name,tmp/name)
    ref.generated(tmp,old.EXP/"Shared.java.inc",[
        ("private long last;",(EXP/"Overlay.java.inc").read_text(encoding="utf8")+"\n    private long last;"),
        ('signal=method("getOutputSignal");','''signal=method("getOutputSignal");
            entries=barrel.getDeclaredMethod(names.getProperty("getItems"));
            entries.setAccessible(true);'''),
        ("replace(2,n);",'if (policy.equals("C")) commitList(barrels[2],index,n); else replace(2,n);'),
        ('else if (policy.equals("P") || (index==0 && policy.equals("C"))) publish();',
         '''else if (policy.equals("P")) publish();
            else if (policy.equals("C")) notifyNow(barrels[2],index,n);''')])
    ref.generated(tmp,old.EXP/"Probe.java",[
        ("static World active;",(EXP/"Read.java.inc").read_text(encoding="utf8")+"\n    static World active;"),
        ('if (!Agent.names.getProperty("ComparatorBlock").equals(name)) return null;',
         '''if (Agent.names.getProperty("BaseContainerBlockEntity").equals(name)) return container(raw);
        if (!Agent.names.getProperty("ComparatorBlock").equals(name)) return null;''')])
    with patch.object(old,"EXP",tmp),patch.multiple(b,
            TYPES=[*b.TYPES,"world.level.block.entity.BaseContainerBlockEntity"],
            METHODS={**b.METHODS,"BarrelBlockEntity":["getItems()"]}):
        return BASE(root)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with patch.multiple(old,build=build,sources=sources):
        old.run(parser.parse_args().output)
