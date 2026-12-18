from pathlib import Path
import tempfile
import unittest

import vault190 as v
import vault190_runs as runs


class Checkpoint(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.tmp=Path(d.name)
        self.worlds=runs.fixture(self.tmp)
        self.store=self.tmp/"vault"

    def test_refuse_mixed_input_and_existing_target(self):
        old,new,_=self.worlds
        first=v.snapshot(old,self.store,"sector")
        with self.assertRaisesRegex(ValueError,"mixed"):
            v.snapshot(new,self.store,"sector",v.inspect(old)[0])
        self.assertEqual(first,v.head(self.store))
        with self.assertRaisesRegex(ValueError,"fresh"):
            v.recover(self.store,new)

    def test_cut_points_and_missing_pack(self):
        results=runs.glitches(self.tmp,self.worlds)
        self.assertEqual([r["fault"] for r in results if r["prior"]],["payload","manifest","publish"])
        self.assertEqual([r["fault"] for r in results if r["rejected"]],
                         ["missing_base","missing_current","mixed_player","mixed_region","mixed_ledger","mixed_manifest"])

    def test_refuse_paths(self):
        for path in ("a/../x","/a","a//b","x:/foo","a/..","b.","b ","NUL","a\\b"):
            with self.assertRaisesRegex(ValueError,"unsafe"):
                v.safe(path)
        with self.assertRaisesRegex(ValueError,"key"):
            v.recover(self.worlds[0],self.tmp/"dest","../old")

    def test_empty_files_and_multiple_generations(self):
        for world in self.worlds:
            (world/"empty/zero").touch()
        for method in v.METHODS:
            rows=runs.sample(self.tmp,"fixture",0,method,self.worlds)
            self.assertEqual(len(rows),3)
            self.assertTrue(all(r["verified"] for r in rows))
            if method=="sector":
                self.assertGreater(rows[1]["inherited_B"],1000000)
                self.assertGreater(rows[2]["stored_B"],1000000)

    def test_changed_input_during_backup(self):
        import unittest.mock as mock
        current=self.worlds[0]
        parent=v.snapshot(current,self.store,"file")
        real=v.pack
        def swap(root,*args):
            (root/"level.dat").write_bytes(b"changed")
            return real(root,*args)
        with mock.patch.object(v,"pack",swap),self.assertRaisesRegex(ValueError,"changed file"):
            v.snapshot(current,self.store,"file")
        self.assertEqual(parent,v.head(self.store))

    def test_unreferenced_sidecar_rejected(self):
        old=self.worlds[0]
        key=v.snapshot(old,self.store,"copy")
        (self.store/key/"tree/extra.mcc").touch()
        with self.assertRaisesRegex(ValueError,"changed copy"):
            v.recover(self.store,self.tmp/"restored")
        self.assertFalse((self.tmp/"restored").exists())

    def test_span_reuses_ancestors_after_reordering(self):
        root=self.worlds[0]
        region=root/"region/r.0.0.mca"
        a,b,c,d=(letter*4096 for letter in (b"a",b"b",b"c",b"d"))
        states=(a+b+c+b"tail",b+c+d+b"tail",c+d+b+b"tail",b+c+d+b"tail")
        keys=[]
        for data in states:
            region.write_bytes(data)
            keys.append(v.snapshot(root,self.store,"span"))
        for i,(key,data) in enumerate(zip(keys,states)):
            target=self.tmp/("final"+str(i))
            v.recover(self.store,target,key)
            self.assertEqual(data,(target/"region/r.0.0.mca").read_bytes())
            if i>1:
                self.assertEqual((self.store/key/"pack").stat().st_size,0)
        with (self.store/keys[0]/"pack").open("r+b") as f:
            refs=v.read(self.store,keys[0])["refs"]["region/r.0.0.mca"]
            f.seek(refs[0][1]+4096)
            f.write(b"X")
        with self.assertRaisesRegex(ValueError,"changed"):
            v.recover(self.store,self.tmp/"bad")


if __name__=="__main__":
    unittest.main()
