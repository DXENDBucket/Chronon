import gzip
import unittest
from unittest.mock import patch
import packed157_report as r


class Frozen(unittest.TestCase):
    def test_ordered_values(self):
        a=r.nbt.compound(gzip.decompress((r.d.EXP/"boundary/0A157C.dat").read_bytes()))
        views=[r.decode(a[f"k{k}".encode()],k) for k in r.CUTS]
        self.assertEqual(sum(t["entities"] for t in views),3840)
        self.assertEqual([v["stone"] for v in views[-5:]],[64,65,126,127,128])
        tag=a[b"k504"]
        cells=tag[1][1]
        for y,key,value in ((4,b"x",-1),(5,b"Work",7),(6,b"TransferCooldown",1)):
            cell=next(t for t in cells if r.integer(t,b"y")==y)
            with self.subTest(field=key),patch.dict(cell,{key:(3,value.to_bytes(4,"big",signed=True))}),self.assertRaises(ValueError):
                r.decode(tag,504)
        with self.assertRaises(ValueError):
            r.decode(a[b"k520"],528)


if __name__=="__main__":
    unittest.main()
