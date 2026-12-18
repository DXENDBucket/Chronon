"""Compression-only replay of the 56 intact terminal images, with ordered result collection."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sys
import time
import zlib

import record176_report as report
from record176_runs import EXP,lab,check

FRAME="56/frames/56A176C.bin"
ARMS=("61","64","11","14")
ORDERS=(ARMS,ARMS[::-1],("11","61","14","64"))


def contents(root):
    return [plain for i,(_,_,plain) in enumerate(report.frames(root/FRAME)) if i>=56]


def run(root,out):
    blobs=contents(root)
    check(len(blobs)==56,"terminal sweep")
    results=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for repeat,order in enumerate((ARMS,*ORDERS),-1):
            for arm in order:
                def encode(blob):
                    return zlib.compress(blob,int(arm[0]))
                wall=time.perf_counter_ns()
                cpu=time.process_time_ns()
                parts=list(map(encode,blobs) if arm[1]=="1" else pool.map(encode,blobs))
                elapsed=time.perf_counter_ns()-wall
                consumed=time.process_time_ns()-cpu
                check(all(zlib.decompress(b)==a for a,b in zip(blobs,parts,strict=True)),"loss")
                results.append(dict(pair=repeat,arm=arm,ns=elapsed,cpu=consumed,
                    size=sum(map(len,parts)),sectors=sum((len(b)+5+4095)//4096 for b in parts),
                    digest=hashlib.sha256(b"".join(parts)).hexdigest()))
    meta=dict(source=lab.digest(Path(__file__)),input=lab.digest(root/FRAME),python=sys.version,
              zlib=zlib.ZLIB_RUNTIME_VERSION,results=results)
    with out.open("x",encoding="utf8",newline="\n") as f:
        f.write(json.dumps(meta,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    run(args.input,args.output)
