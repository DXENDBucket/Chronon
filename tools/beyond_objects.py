"""Rebuild the Beyond Objects tables offline from archived records and compare every byte."""
import argparse
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
REPORTS=("cuts123","palette124","interval125","clock126","vanilla127","joint128","planes129","restore130")


def verify(folder,reports=REPORTS,first=123,extra=None):
    if extra is None:
        extra={128:"latency.html"}
    total=0
    for n,stem in enumerate(reports,first):
        exp=ROOT/"experiments"/str(n)
        dest=folder/str(n)
        subprocess.run([sys.executable,"-S","-X","utf8",ROOT/"tools"/(stem+"_report.py"),
                        exp,"--output",dest],check=True,cwd=ROOT)
        expected={p.name for p in exp.glob("*.csv")}
        if n in extra:
            expected.add(extra[n])
        actual={p.name for p in dest.iterdir()}
        if not expected or actual!=expected:
            raise ValueError(f"round {n}, missing {expected-actual}, extra {actual-expected}")
        digest=hashlib.sha256()
        for filename in sorted(expected):
            data=(dest/filename).read_bytes()
            if data!=(exp/filename).read_bytes():
                raise ValueError(f"round {n}, different bytes in {filename}")
            digest.update(filename.encode()+b"\0"+hashlib.sha256(data).digest())
        print(n,len(expected),digest.hexdigest(),flush=True)
        total+=len(expected)
    print(f"{total} outputs matched",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        verify(Path(tmp))
