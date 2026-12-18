import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cold162_report as r
from checkpoint162 import freeze,restore,current,publish


PATH=r.d.EXP/"runs"


class Checkpoints(unittest.TestCase):
    def test_coherence(self):
        a,b=[(PATH/(j+".pack")).read_bytes() for j in ("Ccut","Cnext")]
        self.assertNotEqual(a[24:56],b[24:56])
        self.assertNotEqual(a[8:16],b[8:16])
        with self.assertRaisesRegex(ValueError,"mixed world"):
            restore(b,a[24:56])
        for bad in (b[:8]+a[8:12]+b[12:],a[:10],b[:-1],b+a,b[:123]):
            with self.assertRaises(ValueError): restore(bad)
        for name,step in (("Ccut",7),("Cnext",8)):
            raw=(PATH/(name+".bin")).read_bytes()
            data=(PATH/(name+".dat")).read_bytes()
            k,record,storage,words=restore((PATH/(name+".pack")).read_bytes())
            self.assertEqual((step,data),(k,storage))
            self.assertEqual(r.decoded(raw),r.decoded(record))
            with self.assertRaisesRegex(ValueError,"word mismatch"):
                freeze(raw,data,k,(words[0]^1,words[1]),bytes(32))

    def test_delayed_and_corrupt_root(self):
        a,b=[(PATH/(j+".pack")).read_bytes() for j in ("Ccut","Cnext")]
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)
            publish(f,a,0)
            publish(f,b,7)
            for wrong,prev in ((a,0),(a,8),(b,8)):
                with self.assertRaisesRegex(ValueError,"stale"): publish(f,wrong,prev)
            self.assertEqual(current(f),b)
            (f/"cut-8").write_bytes(a)
            with self.assertRaisesRegex(ValueError,"wrong generation"): current(f)

    def test_pending_tick(self):
        real=r.decoded((PATH/"Cnext.bin").read_bytes())
        t,=real[b"block_ticks"][1][1]
        self.assertEqual(r.disk(PATH,"Cnext",8)["pending"],2)
        with patch.dict(t,{b"t":(3,(3).to_bytes(4,"big"))}),patch.object(r,"decoded",return_value=real):
            with self.assertRaisesRegex(ValueError,"deadline"): r.disk(PATH,"Cnext",8)
        lines=(PATH/"Ceight.txt").read_text().splitlines()
        at=next(i for i,l in enumerate(lines) if l.startswith("SH tick=10 "))
        lines[at]=lines[at].replace("signal=1","signal=0")
        with self.assertRaises(ValueError): r.trace("Ceight",lines,8,18)


if __name__=="__main__":
    unittest.main()
