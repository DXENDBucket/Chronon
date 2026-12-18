import unittest
import deep145_report as r


class Snapshots(unittest.TestCase):
    def test_slot_boundary(self):
        # The first stack reaches 64 at step 520. The next production tick needs a second slot.
        def row(k,n,slots):
            return dict(step=k,encodes=n,exports=3840*n,items=3840*slots)
        for slots in (2,3,4):
            r.exports(row(528,2,slots))
        for case in (row(527,2,3),row(529,2,3),dict(row(528,2,3),exports=7679),
                     dict(row(528,2,3),items=11519),row(528,2,5)):
            with self.assertRaisesRegex(ValueError,"output lists"):
                r.exports(case)

    def test_final_inventory(self):
        raw=(r.d.EXP/"final/0A145C-99.bin").read_bytes()
        chunk=r.previous.disk(raw,99)
        self.assertEqual(chunk["product"],5898240)
        with self.assertRaisesRegex(ValueError,"coordinates"):
            r.previous.disk(raw,98)


if __name__=="__main__":
    unittest.main()
