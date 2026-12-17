import unittest

import cuts123_report as r


class Cuts(unittest.TestCase):
    def setUp(self):
        with (r.d.EXP/"runs/0A123D.anvil").open("rb") as f:
            for _ in range(2):
                size=r.nbt.take(f,4)
                self.raw=r.nbt.decode(size+r.nbt.take(f,int.from_bytes(size,"big")))
        self.root=r.nbt.compound(self.raw)
        self.entries=self.root[b"block_entities"][1][1]

    def reject(self):
        with self.assertRaises(ValueError):
            r.disk(r.named(b"",10,self.root),2,9,{})

    def test_wrong_slot_preserves_total(self):
        e=next(t for t in self.entries if r.integer(t,b"y")==4)
        e[b"Items"][1][1][0][b"Slot"]=(1,b"\x19")
        self.reject()

    def test_type_change(self):
        e=next(t for t in self.entries if r.integer(t,b"y")==6)
        e[b"TransferCooldown"]=(1,b"\x07")
        self.reject()

    def test_lost_entity(self):
        self.entries.pop()
        self.reject()

    def test_exact_and_first(self):
        prior,first=r.disk(self.raw,2,9,{})
        _,again=r.disk(self.raw,2,9,prior)
        self.assertEqual(0,first["same_items_B"])
        self.assertEqual(again["same_items_B"],first["items_B"])
        self.assertEqual(again["same_entities_B"],first["entities_B"])
        self.assertEqual(first["bodies"],4)

    def test_order_survives(self):
        e=next(t for t in self.entries if r.integer(t,b"y")==4)
        e[b"Items"][1][1].reverse()
        self.assertNotEqual(self.raw,r.named(b"",10,self.root))
        prior,_=r.disk(self.raw,2,9,{})
        _,data=r.disk(r.named(b"",10,self.root),2,9,prior)
        self.assertLess(data["same_entities_B"],data["entities_B"])


if __name__=="__main__":
    unittest.main()
