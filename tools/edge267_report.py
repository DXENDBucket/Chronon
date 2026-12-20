"""Compare coordinates, registry state IDs and biome resource keys before normal simulation."""
import gzip
from io import BytesIO
import struct
from unittest.mock import patch

import edge267_runs as runner
import seam264_report as prev
from seam264_report import d,cli,check,write


def image(folder,j,x,z):
    buf=BytesIO(gzip.decompress((folder/f"{j}-edge-{x}-{z}.gz").read_bytes()))
    check(struct.unpack(">ii",buf.read(8))==(x,z),"image coordinate")
    states=[]
    biomes=[]
    for _ in range(24):
        values=struct.unpack(">4096i",buf.read(16384))
        check(min(values)>=0,"unregistered block")
        states.extend(values)
        for i in range(64):
            n=struct.unpack(">H",buf.read(2))[0]
            name=buf.read(n)
            check(len(name)==n and name.startswith(b"minecraft:"),"biome key")
            biomes.append(name)
    check(not buf.read(1),"trailing bytes")
    return states,biomes


def report(root,out):
    with patch.object(d,"sources",runner.sources):prev.report(root,out)
    path=root/"runs"
    rows=[]
    def diff(left,right):return sum(u!=v for u,v in zip(left,right,strict=True))
    for x,z in runner.NEIGHBOURS:
        a,b,c=[image(path,j,x,z) for j in d.JOBS]
        rows.append(dict(x=x,z=z,blocks=len(a[0]),biomes=len(a[1]),plain_blocks=diff(a[0],b[0]),
             shadow_blocks=diff(c[0],b[0]),plain_biomes=diff(a[1],b[1]),shadow_biomes=diff(c[1],b[1])))
    check(all(v["plain_blocks"] and v["plain_biomes"] for v in rows),"weak control")
    write({"edge":rows},out)


if __name__=="__main__":cli(report)
