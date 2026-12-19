"""List nonempty bins from the latest sealed Demo 8 world. Never imports the installation."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import sys

from depot209_report import check,ledger

STORAGE="data/command_storage_chronon.dat"


def catalog(home):
    manifest=json.loads((home/"sealed.json").read_text(encoding="utf8"))
    key=manifest["token"]
    check(re.fullmatch("[a-f0-9]{32}",key) and
          hashlib.sha256((home/"install.json").read_bytes()).hexdigest()==manifest["install"],"generation")
    if STORAGE not in manifest["files"]:
        return []
    path=home/"checkpoints"/key/STORAGE
    check(hashlib.sha256(path.read_bytes()).hexdigest()==manifest["files"][STORAGE],"ledger digest")
    _,ports,_,totals,_,cells=ledger(path)
    locations={p:(x,y,z) for p,x,y,z,owner,mode in ports}
    check(all(sum(c[3+i] for c in cells)==totals[i]-totals[i+2] for i in range(2)),"totals")
    return [(bank,slot,s,d,cap,*locations.get(bank,("unbound","",""))) for bank,slot,cap,s,d in cells]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("installation",type=Path)
    args=parser.parse_args()
    rows=catalog(args.installation)
    writer=csv.writer(sys.stdout,lineterminator="\n")
    writer.writerow(("bank","slot","stone","slate","capacity","x","y","z"))
    writer.writerows(rows)
