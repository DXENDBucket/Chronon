"""Check the changed second digest at its original weight, including all later viewers."""
from functools import lru_cache
from unittest.mock import patch
import fan199_runs as d
from island196_report import audit,ref,check,cli,b

STAGES=("warm","64","1024","2048","4096","6144","8192","unknown")


@lru_cache(None)
def expected(pulse,scene):
    fan=d.FANS[scene]
    original=ref.digest(pulse,fan)
    if not scene:
        return original,0
    ordinary=moved=0
    for i in range(ref.SIZE):
        n=(pulse+7-i%8)//8
        m=n-(i==0)+(i==1)
        ordinary=(31*ordinary+2*n+int(n>=2))&ref.MASK
        moved=(31*moved+2*m+int(m>=2))&ref.MASK
    check(moved!=ordinary,"transient")
    final=(original+(moved-ordinary)*pow(1000003,fan-2,1<<64))&ref.MASK
    return ref.signed(final),ref.signed(moved)


def report(root,out):
    with patch.multiple(ref,FANS=d.FANS,MOVES=d.MOVES,expected=expected),patch.object(b,"STAGES",STAGES):
        b.collect(root,out,d,audit,[])


if __name__=="__main__":
    cli(report)
