import gzip
from pathlib import Path
import random
import tempfile
import unittest

import witness226_report as r


class Witness(unittest.TestCase):
    def test_negative_boundary(self):
        self.assertFalse(r.near(-16,0,(1,-120,8,0)))
        self.assertTrue(r.near(-16,0,(1,-120.0001,8,0)))
        self.assertFalse(r.near(-16,0,(1,-120.0001,8,1)))

    def test_index(self):
        index=r.Distance()
        rng=random.Random(226)
        people={}
        for _ in range(64):
            who=rng.randrange(9)
            if rng.randrange(4): people[who]=(who,rng.uniform(-65,65),rng.uniform(-65,65),rng.randrange(2))
            else: people.pop(who,None)
            roster=tuple(people.values())
            index.move(roster)
            self.assertEqual(index.move(roster),0)
            for x in range(-13,14):
                for z in range(-13,14):
                    expected=sum(r.near(x,z,p) for p in roster)
                    self.assertEqual(index.count[(x,z)],expected)

    def test_corruption(self):
        path=r.d.EXP/"runs"
        j="0T"
        ev=r.events(path,j)
        raw=gzip.decompress((path/(j+"-points226.bin.gz")).read_bytes())
        result=r.r.one(path,j,second_positions=r.d.PATHS[j][2])
        for field in (0,3,4,5,8,9):
            buf=bytearray(raw)
            i=next(i for i,row in enumerate(r.RECORD.iter_unpack(buf)) if row[3]==111)
            offset=i*r.RECORD.size
            row=list(r.RECORD.unpack_from(buf,offset))
            row[field]^=1
            r.RECORD.pack_into(buf,offset,*row)
            with self.subTest(field=field),self.assertRaises(ValueError):
                next(r.replay(j,buf,ev,result[-1],result[1]))
        reordered=raw[16:32]+raw[:16]+raw[32:]
        with self.assertRaisesRegex(ValueError,"fingerprints"):
            next(r.replay(j,reordered,ev,result[-1],result[1]))

    def test_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=r.d.EXP
            out=Path(tmp)
            r.report(root,out)
            for f in out.glob("*.csv"):
                self.assertEqual(f.read_bytes(),(root/f.name).read_bytes(),f.name)


if __name__=="__main__":
    unittest.main()
