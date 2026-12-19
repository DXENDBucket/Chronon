from collections import defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import depot209_catalog as catalog
import depot209_report as r

BASE=r.d.EXP/"runs"


def rows(j="play"):
    return (BASE/(j+".txt")).read_text().splitlines()


class Depot(unittest.TestCase):
    def test_clean_restarts(self):
        for j in r.CUTS:
            stock=r.disk(BASE,j)
            self.assertEqual(stock["fuel"],2)
            self.assertEqual(stock["bins"]+stock["stored"],1)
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

    def test_reject_old_cut_in_place_of_missing_barrel(self):
        data=gzip.decompress((BASE.parent/"rejected-play.txt.gz").read_bytes())
        self.assertEqual(hashlib.sha256(data).hexdigest(),
                         "4d01acf9aac172047ee8e495cdd77770b3f3a497a308c514e87cf42aa384deef")
        with self.assertRaisesRegex(ValueError,"route, gate and blockage"):
            r.events(data.decode("ascii").splitlines(),"play",defaultdict(list))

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
