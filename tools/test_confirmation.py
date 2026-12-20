"""Regression checks for flight alignment, terrain authority and deployment boundaries."""
import tempfile
import unittest
from pathlib import Path
from struct import pack,unpack
from unittest.mock import patch
import contact275_report as contact
import layer276_runs as layers
import layer276_report as audit
import ground277_runs as pairs
import cell279_report as stale


def bits(v):
    return unpack(">q",pack(">d",v))[0]


class TestConfirmation(unittest.TestCase):
    def test_position_stream_one_to_one(self):
        tx=[dict(event="motion",value=522.5,y=y) for y in (-60,-60+contact.GRAVITY)]
        rx=[dict(event="motion",a=bits(x["value"]),b=bits(x["y"])) for x in tx]
        self.assertEqual(len(contact.input_pairs(tx,rx)),2)
        for bad in (rx[:1],rx[::-1],rx+rx[:1],[rx[0],rx[1]|dict(b=bits(-60))]):
            with self.assertRaises(ValueError):contact.input_pairs(tx,bad)

    def test_existing_target_region_is_never_fresh(self):
        layers_in=[{b"block":(8,b"minecraft:"+kind),b"height":(3,n.to_bytes(4,"big"))}
                   for kind,n in ((b"bedrock",1),(b"dirt",2),(b"grass_block",1))]
        options={b"biome":(8,b"minecraft:plains"),b"features":(1,b"\0"),b"lakes":(1,b"\0"),
                 b"layers":(9,(10,layers_in))}
        gen={b"type":(8,b"minecraft:flat"),b"settings":(10,options)}
        dim={b"type":(8,b"minecraft:overworld"),b"generator":(10,gen)}
        data={b"WorldGenSettings":(10,{b"dimensions":(10,{b"minecraft:overworld":(10,dim)})})}
        with tempfile.TemporaryDirectory(dir=layers.lab.ROOT/".local") as tmp, \
             patch.object(layers.nbt,"compound",return_value={b"Data":(10,data)}):
            root=Path(tmp)
            (root/"level.dat").write_bytes(b"")
            (root/"region").mkdir()
            self.assertEqual(layers.contract(root)["floor"],-61)
            with patch.dict(options,{b"features":(1,b"\1")}):
                with self.assertRaises(ValueError):layers.contract(root)
            with patch.dict(layers_in[-1],{b"block":(8,b"minecraft:air")}):
                with self.assertRaises(ValueError):layers.contract(root)
            (root/"region/r.7.0.mca").touch()
            with self.assertRaises(ValueError):layers.contract(root)

    def test_boundaries(self):
        self.assertEqual(contact.GRAVITY,-0.0784000015258789)
        self.assertEqual(stale.actual_id(),"9")
        self.assertEqual(pairs.JOBS,"0BM 1BM 3BM 2BM 4BM 5BM 6EM 7EM".split())
        self.assertEqual(contact.support((contact.d.EXP/"runs/0BM-site7.bin").read_bytes()),
                         "minecraft:grass_block")

    def test_collision_receipts_cannot_be_empty(self):
        with tempfile.TemporaryDirectory(dir=layers.lab.ROOT/".local") as tmp:
            folder=Path(tmp)
            path=folder/"run-user-cursor.csv"
            for rows in ("","guard,1\n","cursor,212995\n","guard,1\nraw,1\n","guard,1\ncursor,212995\nextra,0\n"):
                path.write_text("event,value\n"+rows)
                with self.assertRaises(ValueError):audit.guard(folder,"run","user")
            path.write_text("event,value\nguard,1\ncursor,212995\nwarp,1\n")
            self.assertEqual(audit.guard(folder,"run","user")["grab"],1)


if __name__=="__main__":unittest.main()
