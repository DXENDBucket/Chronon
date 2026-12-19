"""Rebuild every published ledger independently. Prove what each exclusive read replaces."""
from functools import lru_cache
import struct

import island196_runs as d
import bound192_report as b
from bound192_report import ref,check,cli,SIZE
from record176_report import crc32c


@lru_cache(None)
def image(pulse):
    take=1024*min(pulse+1,127)
    give=1024*pulse
    v=[0x43480401,SIZE,100000000,1,pulse+1,0,take,0,give,take-give,*range(SIZE)]
    if take>give:
        for i in range(pulse%8,SIZE,8):
            v.extend((i,1,1))
    crc=crc32c(struct.pack(f">{len(v)}I",*v))
    return crc-2**32 if crc>=2**31 else crc


def audit(rows,j):
    exclusive=j[-1]=="N"
    normalized=[]
    for i,r in enumerate(rows):
        # The opaque callback occurs after the production phase, twice per tick.
        warm=exclusive and 0<i<=896 and i%8==0
        reuse=SIZE*int(warm)
        skipped=reuse-int(warm)*r["taken"]
        clear=2*int(exclusive and i>=896)
        check((r["bank"],r["reuse"],r["signals"],r["clear"])==
              (int(j[-1]!="R"),reuse,reuse,clear),"ownership")
        check(r["crc"]==(image(i//8) if i%8==0 else 0),"wire")
        normalized.append(dict(r,holds=r["holds"]+reuse,lookups=r["lookups"]+skipped,
                               reads=r["reads"]+26*reuse+skipped))
    # Add back only the input work justified by the proof. Output queries
    # must match the exact D or I model including every opaque reread.
    ref.audit(normalized,"D" if exclusive else "I")
    b.calls(normalized,1)
    if j[0]=="P":
        check(rows[-1]["begin"]>49_000_000_000,"paced clock")


def report(root,out):
    groups=[(m+str(i),m+str(i)+a,m+str(i)+z)
            for m in "SP" for i in range(3) for a,z in (("RC","CN","RN") if m=="S" else ("RN",))]
    b.collect(root,out,d,audit,groups)


if __name__=="__main__":
    cli(report)
