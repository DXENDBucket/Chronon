from collections import defaultdict
import gzip
from pathlib import Path
import tempfile
import unittest
import network202_report as r

BASE=r.d.EXP/"runs"


class Network(unittest.TestCase):
    def test_cut_and_restore(self):
        for j in r.CUTS:
            stock=r.disk(BASE,j)
            self.assertEqual((stock["fuel"],stock["ports"]),(2,5))
            self.assertEqual(stock["held"]+stock["stored"],1)
            r.events((BASE/(j+".txt")).read_text().splitlines(),j,defaultdict(list))

    def test_geometry(self):
        self.assertEqual(r.geometry(True,24),(2,118,False))
        self.assertEqual(r.geometry(True,25),(1,121,True))
        with self.assertRaises(ValueError): r.geometry(False,25)

    def test_placed_blocks(self):
        blocks={}
        for file in ("play.bin","play-east.bin"):
            root=r.nbt.compound(r.nbt.decode((BASE/file).read_bytes()))
            blocks.update(r.physical(root))
        self.assertEqual(len(blocks),8192)
        r.placed(blocks)
        for p,kind in (((16,-60,5),"bridge"),((11,-60,5),"brick"),((19,-60,5),"cores")):
            with self.assertRaisesRegex(ValueError,kind):
                r.placed(blocks|{p:b"minecraft:air"})

    def test_lost_marker_and_wrong_owner(self):
        rows=(BASE/"play.txt").read_text().splitlines()
        for match in ("LIVE reply bound=4","[Server] VERIFIED_MINED",",4,0,1,1,0,",
                      ",3,3,1,-2,-2,",",4,0,1,-2,-2,0,0,0,0,0,1,0,"):
            i=next(i for i,s in enumerate(rows) if match in s)
            with self.assertRaises(ValueError):
                r.events(rows[:i]+rows[i+1:],"play",defaultdict(list))

    def test_stale_connectivity(self):
        rows=(BASE/"play.txt").read_text().splitlines()
        i=next(i for i,s in enumerate(rows) if s.startswith("LIVE pipes=") and ",2,24,118," in s
               and rows[i-1].endswith(",CUT"))
        rows[i]=rows[i].replace(",2,24,118,",",1,25,121,")
        with self.assertRaisesRegex(ValueError,"stale bridge"):
            r.events(rows,"play",defaultdict(list))

    def test_missing_intermediate_and_wrong_order(self):
        rows=(BASE/"play.txt").read_text().splitlines()
        i=next(i for i,s in enumerate(rows) if ",4,0,1,0,0,0,0,0,1,0,0,0,1,OPEN" in s)
        corrupted=rows.copy()
        corrupted[i]=rows[i].replace(",0,0,0,1,0,0,0,1,OPEN",",0,0,0,0,1,0,0,1,OPEN")
        with self.assertRaisesRegex(ValueError,"postcondition"):
            r.events(corrupted,"play",defaultdict(list))
        rows[i],rows[i-1]=rows[i-1],rows[i]
        with self.assertRaisesRegex(ValueError,"order"):
            r.events(rows,"play",defaultdict(list))

    def test_cold_transfer_and_delay(self):
        rows=(BASE/"resume.txt").read_text().splitlines()
        for match in (",0,3,1,2,0,","LIVE reply port=0 line=3"):
            i=next(i for i,s in enumerate(rows) if match in s)
            with self.assertRaises(ValueError):
                r.events(rows[:i]+rows[i+1:],"resume",defaultdict(list))
        with self.assertRaises(ValueError):
            r.events([s for s in rows if not s.startswith("LIVE signal=")],"resume",defaultdict(list))

    def test_counters_and_docks(self):
        data=gzip.decompress((BASE/"play.dat").read_bytes())
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"broken.dat"
            for magic in (b"CH\x07\x01",b"CH\x07\x02"):
                raw=bytearray(data)
                raw[raw.index(magic)+8]^=1
                path.write_bytes(gzip.compress(raw))
                with self.assertRaisesRegex(ValueError,"CRC"): r.ledger(path)


if __name__=="__main__":
    unittest.main()
