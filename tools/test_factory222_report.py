from pathlib import Path
import gzip
import tempfile
import unittest

import factory222_report as r

BASE=r.lab.ROOT/"experiments/222/runs"


def rows(j):
    return (BASE/f"{r.STAGES[j]}.txt").read_text(encoding="ascii").splitlines()


class Factory(unittest.TestCase):
    def test_clean(self):
        for j in range(3):
            r.disk(BASE,j)
            self.assertEqual(r.events(rows(j),j)["positive"],(6,8,0)[j])

    def test_invented_transaction(self):
        for j,field in [(0,10),(1,9),(2,11)]:
            data=rows(j)
            i=next(i for i,line in enumerate(data) if line.startswith("LIVE dispatch=") and
                   (j==2 or r.numbers(line)[10]==(-3 if j==0 else 1)))
            row=r.numbers(data[i])
            row[field]+=1
            data[i]="LIVE dispatch="+",".join(map(str,row))
            with self.assertRaisesRegex(ValueError,"selection"): r.events(data,j)

    def test_missing_receipt(self):
        for label in ("LIVE dispatch=","LIVE depot="):
            data=rows(1)
            del data[next(i for i,line in enumerate(data) if line.startswith(label))]
            with self.assertRaises(ValueError): r.events(data,1)

    def test_missing_work(self):
        data=rows(0)
        i=next(i for i,line in enumerate(data) if line.startswith("LIVE move=") and ",0,0,0,-1,-1," in line)
        del data[i]
        with self.assertRaises(ValueError): r.events(data,0)

    def test_invalid_disk_stock(self):
        data=bytearray(gzip.decompress((BASE/"produce.dat").read_bytes()))
        data[data.index(b"CH\x0a\x03")+12]^=1
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp)/"produce.dat").write_bytes(gzip.compress(data))
            with self.assertRaisesRegex(ValueError,"array checksum"): r.disk(Path(tmp),0)


if __name__=="__main__":
    unittest.main()
