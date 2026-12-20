"""Deliberately break different layers of the remote-workshop archive after digest verification."""
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import client12_report as r

BASE=r.d.EXP/"runs"


class Replay(unittest.TestCase):
    def setUp(self):
        self.rows=(BASE/"visit.txt").read_text(encoding="ascii").splitlines()
        self.clients=json.loads((BASE/"manifest.json").read_text(encoding="ascii"))["clients"]
        self.receipt=r.disk(BASE,0)[1]

    def reject(self,reason):
        with self.assertRaisesRegex(ValueError,reason):
            r.events(self.rows,self.clients,0,self.receipt)

    def test_repeated_version(self):
        first,second,*_=self.clients["east"]["latencies"]
        second[2]=first[2]
        self.reject("stale client response")

    def test_lost(self):
        self.clients["west"]["latencies"].pop()
        self.reject("missing response")

    def test_stale_after_dimension_change(self):
        i=next(i for i,x in enumerate(self.rows) if " now=LIVE fresh=STALE " in x)
        old=self.rows[i][11:]
        wrong=old.replace("fresh=STALE","fresh=KNOWN")
        # A client and a server might agree on an invalid interpretation of the last wave.
        replies=self.clients["west"]["replies"]
        replies[replies.index(old)]=wrong
        self.rows[i]="LIVE reply "+wrong
        self.reject("history age")

    def test_late_chunk_flag(self):
        i=next(i for i,x in enumerate(self.rows) if " now=LIVE fresh=STALE " in x)
        self.rows[i]=self.rows[i].replace("sim=1","sim=0")
        with self.assertRaisesRegex(ValueError,"wrong activity frame"):
            r.timing(self.rows,0)

    def test_indication_one_tick_late(self):
        i=next(i for i,x in enumerate(self.rows) if re.match(r"LIVE signal=\d+,4,1$",x))
        t,p,value=r.numbers(self.rows[i])
        self.rows[i]=f"LIVE signal={t+1},{p},{value}"
        self.reject("comparator microtiming")

    def test_teleport_without_arrival(self):
        i=self.rows.index("[Server] VERIFIED_RETURN_REQUEST")
        j=next(i+k for k,x in enumerate(self.rows[i:]) if re.match(r"LIVE site=\d+,33,send,ChrononTwo",x))
        del self.rows[j]
        with self.assertRaisesRegex(ValueError,"no visibility on arrival"):
            r.timing(self.rows,0)

    def test_wrong_winner(self):
        i=next(i for i,x in enumerate(self.rows) if x.startswith("LIVE relay="))
        self.rows[i]=self.rows[i].replace(",4,0,1,",",6,0,1,")
        self.reject("single commit")

    def test_competitor_missing(self):
        i=next(i for i,x in enumerate(self.rows) if x.startswith("LIVE relay="))
        j=next(i+k for k,x in enumerate(self.rows[i:]) if re.match(r"LIVE dispatch=\d+,6,",x))
        del self.rows[j]
        self.reject("missing attempt")

    def test_intermediate_balance(self):
        i=next(i for i,x in enumerate(self.rows) if re.match(r"LIVE dispatch=\d+,0,0,4,99999999,1,0,0,0,0,1,",x))
        self.rows[i]=self.rows[i][:-1]+"1"
        self.reject("intermediate stock")

    def test_failed_delivery(self):
        i=next(i for i,x in enumerate(self.rows) if re.match(r"LIVE dispatch=\d+,6,.*,-3,",x))
        self.rows[i]=self.rows[i].replace(",-3,",",1,")
        self.reject("single commit")

    def test_wake_during_observation(self):
        i=self.rows.index("[Server] VERIFIED_PAIRED")
        j=next(i+k for k,x in enumerate(self.rows[i:]) if re.match(r"LIVE move=\d+,5,5,",x))
        self.rows[j]=self.rows[j].replace("CHUNK","BARREL")
        self.reject("observation changed result")

    def test_cold_duplicate(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)
            for f in BASE.glob("cold*"): shutil.copyfile(f,path/f.name)
            shutil.copyfile(BASE/"visit-east.nbt",path/"cold-east.nbt")
            with self.assertRaisesRegex(ValueError,"retained product"):
                r.disk(path,1)


if __name__=="__main__": unittest.main()
