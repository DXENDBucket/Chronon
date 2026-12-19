from collections import defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import depot209_catalog as catalog
import power216_report as r

BASE=r.d.EXP/"runs"


def rows(j="play"):
    return (BASE/(j+".txt")).read_text().splitlines()


class Power(unittest.TestCase):
    def test_clean_restarts(self):
        for j in r.CUTS:
            stock=r.disk(BASE,j)
            self.assertEqual(stock["fuel"],3)
            self.assertEqual(stock["bins"]+stock["pickedSlate"],1)
            self.assertEqual(stock["storedEnergy"],4)
            r.events(rows(j),j,defaultdict(list))

    def test_bad_storage_frames(self):
        data=gzip.decompress((BASE/"play.dat").read_bytes())
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"broken.dat"
            for magic in (b"CH\x07\x01",b"CH\x07\x02",b"CH\x08\x03"):
                raw=bytearray(data)
                raw[raw.index(magic)+8]^=1
                path.write_bytes(gzip.compress(raw))
                with self.assertRaisesRegex(ValueError,"CRC"): r.ledger(path)

    def test_last_sealed_catalog(self):
        with tempfile.TemporaryDirectory() as tmp:
            home=Path(tmp)
            key="e"*32
            path=home/"checkpoints"/key/catalog.STORAGE
            path.parent.mkdir(parents=True)
            (home/"install.json").write_bytes(b"{}")
            for j in r.CUTS:
                data=(BASE/(j+".dat")).read_bytes()
                path.write_bytes(data)
                meta=dict(token=key,install=hashlib.sha256(b"{}").hexdigest(),
                          files={catalog.STORAGE:hashlib.sha256(data).hexdigest()})
                (home/"sealed.json").write_text(json.dumps(meta))
                self.assertEqual(catalog.catalog(home),[(0,r.SLOT,0,1,1,7,-60,4)] if j=="play" else [])
                path.write_bytes(data+b"?")
                with self.assertRaisesRegex(ValueError,"ledger digest"): catalog.catalog(home)

    def test_receipt_is_not_optional(self):
        lines=rows()
        i=next(i for i,s in enumerate(lines) if s.startswith("LIVE depot="))
        with self.assertRaisesRegex(ValueError,"warehouse receipt"):
            r.events(lines[:i]+lines[i+1:],"play",defaultdict(list))
        lines[i]=lines[i].replace(",99999999,",",99999998,")
        with self.assertRaisesRegex(ValueError,"warehouse receipt"):
            r.events(lines,"play",defaultdict(list))

    def test_filter_swap(self):
        lines=[s.replace("outlet=4 ship 0 99999999 stone","outlet=4 ship 0 99999999 slate") for s in rows()]
        with self.assertRaisesRegex(ValueError,"warehouse receipt"):
            r.events(lines,"play",defaultdict(list))

    def test_power_corruption(self):
        data=gzip.decompress((BASE/"play.dat").read_bytes())
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"broken.dat"
            raw=bytearray(data)
            raw[raw.index(b"CH\x09\x04")+8]^=1
            path.write_bytes(gzip.compress(raw))
            with self.assertRaisesRegex(ValueError,"power CRC"): r.power(path)

    def test_changed_source(self):
        for kind,old,new in (("LIVE burn=",",4,0,8",",4,0,12"),
                             ("LIVE motor=",",3,0,-1,2,3,",",3,0,-1,2,4,"),
                             ("LIVE motor=",",0,0,4,0,-1,",",0,0,0,0,-1,"),
                             ("LIVE reply grid=0", "supply=4(8)/4(8)", "supply=0(0)/0(0)")):
            lines=rows()
            i=next(i for i,s in enumerate(lines) if s.startswith(kind) and old in s)
            lines[i]=lines[i].replace(old,new,1)
            with self.assertRaisesRegex(ValueError,"energy sequence"):
                r.events(lines,"play",defaultdict(list))

    def test_missing_work(self):
        for marker in ("LIVE burn=","LIVE motor=","LIVE power="):
            lines=rows()
            i=next(i for i,s in enumerate(lines) if s.startswith(marker))
            with self.assertRaises(ValueError):
                r.events(lines[:i]+lines[i+1:],"play",defaultdict(list))

    def test_summary_must_follow_port_service(self):
        lines=rows()
        i=next(i for i,s in enumerate(lines) if s.startswith("LIVE power="))
        lines[i-1],lines[i]=lines[i],lines[i-1]
        with self.assertRaisesRegex(ValueError,"power summary order"):
            r.events(lines,"play",defaultdict(list))

    def test_reload_charge(self):
        for job in ("resume","reopen"):
            lines=[s.replace("stored=4 ","stored=8 ") for s in rows(job)]
            with self.assertRaisesRegex(ValueError,"energy reload"):
                r.events(lines,job,defaultdict(list))

    def test_local_owner_remote_bank(self):
        lines=rows()
        i=next(i for i,s in enumerate(lines) if ",3,3,0,-2,-2," in s and s.endswith("CUT"))
        lines[i]=lines[i].replace(",-2,-2,",",0,0,").replace("CUT","OPEN")
        k=next(k for k in range(i,len(lines)) if lines[k].startswith("LIVE pipes="))
        lines[k]=lines[k].rsplit(",",1)[0]+",0"
        with self.assertRaisesRegex(ValueError,"west split"):
            r.events(lines,"play",defaultdict(list))

    def test_cold_transfer_and_delay(self):
        lines=rows("resume")
        for match in (",0,3,0,2,0,","LIVE reply port=0 line=3","LIVE reply outlet=0 ship"):
            i=next(i for i,s in enumerate(lines) if match in s)
            with self.assertRaises(ValueError):
                r.events(lines[:i]+lines[i+1:],"resume",defaultdict(list))
        with self.assertRaises(ValueError):
            r.events([s for s in lines if not s.startswith("LIVE signal=")],"resume",defaultdict(list))

    def test_cannot_overflow_or_double_claim(self):
        for j,match,new in (("play",",3,3,1,-3,0,",",3,3,1,2,0,"),
                            ("reopen",",0,3,0,0,0,",",0,3,0,2,0,")):
            lines=rows(j)
            i=next(i for i,s in enumerate(lines) if s.startswith("LIVE move=") and match in s)
            lines[i]=lines[i].replace(match,new,1)
            with self.assertRaisesRegex(ValueError,"early output"):
                r.events(lines,j,defaultdict(list))


if __name__=="__main__":
    unittest.main()
