"""Verify the save cooldown in the locally supplied 1.21.1 server, without redistributing class data."""
import json
from pathlib import Path
import os
import re
import subprocess
import tempfile

from loader_buildable import lab,base,check


def verify():
    ref=json.loads((lab.ROOT/"experiments/162/runs/manifest.json").read_text())
    check(lab.digest(base.BUNDLE)==ref["bundle"] and lab.digest(base.MAPPINGS)==ref["mappings"],"game inputs")
    text=base.MAPPINGS.read_text(encoding="utf8")
    def mapped(cls):
        section=text.split("\nnet.minecraft.server.level."+cls+" -> ")[1]
        return section.partition(":")[0],re.split(r"\n[^ #\n]",section,maxsplit=1)[0]
    owner,block=mapped("ChunkMap")
    holder,_=mapped("ChunkHolder")
    def key(target):
        field,=re.findall(re.escape(target)+r" -> (\w+)",block)
        return field
    name=key("boolean saveChunkIfNeeded(net.minecraft.server.level.ChunkHolder)")
    cooldown=key("int EAGER_CHUNK_SAVE_COOLDOWN_IN_MILLIS")
    table=key("it.unimi.dsi.fastutil.longs.Long2LongMap chunkSaveCooldowns")
    with tempfile.TemporaryDirectory() as tmp:
        jars=base.unpack(Path(tmp))
        check([lab.digest(j) for j in jars]==ref["libraries"],"runtime")
        code=subprocess.check_output([lab.BIN/"javap","-p","-c","-constants","-classpath",
                os.pathsep.join(map(str,jars)),owner],text=True,encoding="utf8",errors="replace")
    check("int "+cooldown+" = 10000;" in code,"field")
    body=code.split("private boolean "+name+"("+holder+");",1)[1].split("\n\n",1)[0]
    for token in ("Field "+table+":","Long2LongMap.getOrDefault","System.currentTimeMillis:",
                  "lcmp","ifge","ireturn","Field "+table+":","long 10000l","ladd","Long2LongMap.put:"):
        check(token in body,"code shape "+token)
        body=body.split(token,1)[1]
    print("1.21.1 ChunkMap.saveChunkIfNeeded uses System.currentTimeMillis, 10000 ms cooldown")


if __name__=="__main__":
    verify()
