"""Locate the empty-server latency packet path without distributing class files."""
import re
import subprocess
from pathlib import Path
import tempfile
import cut195_map
from phase200_runs import lab,sites,base,check


def verify():
    cut195_map.verify()
    site,=[s for s in sites() if s.startswith("players ")]
    _,owner,method=site.split()
    text=base.base.MAPPINGS.read_text(encoding="utf8")
    prefix="net.minecraft.network.protocol.game.ClientboundPlayerInfoUpdatePacket"
    packet=text.split("\n"+prefix+" -> ")[1].split(":")[0]
    section=text.split("\n"+prefix+"$Action -> ")[1]
    enum=section.split(":")[0]
    field=section.split(" UPDATE_LATENCY -> ")[1].splitlines()[0]
    with tempfile.TemporaryDirectory() as tmp:
        jars=base.base.unpack(Path(tmp))
        code=subprocess.check_output([lab.BIN/"javap","-p","-c","-classpath",jars[0],owner],
                                      text=True,encoding="utf8",errors="replace")
    body=code.split("public void "+method[:-1]+";",1)[1].split("\n\n",1)[0]
    for key in (r"iadd",r"sipush\s+600",r"if_icmple",r"// class "+packet+r"\b",
                r"// Field "+re.escape(enum)+r"\."+field+r":",r"EnumSet\.of",packet+r'\."<init>"',
                r"invokevirtual",r"iconst_0",r"putfield"):
        found=re.search(key,body)
        check(found is not None,key)
        body=body[found.end():]
    print("PlayerList.tick increments, tests >600, builds UPDATE_LATENCY, broadcasts, resets")


if __name__=="__main__":
    verify()
