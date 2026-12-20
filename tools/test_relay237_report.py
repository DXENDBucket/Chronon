"""Try to preserve the final counts while corrupting earlier decisions or observation."""
from pathlib import Path
from contextlib import redirect_stdout
import gzip
import io
import re
import runpy
import tempfile
import unittest
import relay237_report as r
import tickets237

ROOT=r.d.EXP/"runs"


class OfflineGuard(unittest.TestCase):
    def test_persistent_tickets(self):
        folder=r.d.EXP/"forces"
        for tag,expected in (("seed",[]),("range",[]),("remove-all",[(33,0)])):
            self.assertEqual(tickets237.positions((folder/(tag+".dat")).read_bytes()),expected)

    def test_exact_error(self):
        guard=runpy.run_path(str(r.d.build.GUARD))["server_error"]
        public="[09:44:32] [Yggdrasil Key Fetcher/ERROR]: Failed to request yggdrasil public key"
        failed="[09:44:32] [Server thread/ERROR]: Failed to save chunk [0, 0]"
        offline="server-ip=127.0.0.1\nonline-mode=false\n"
        with tempfile.TemporaryDirectory() as name,redirect_stdout(io.StringIO()) as warning:
            root=Path(name)
            template=root/"default.properties"
            instance=root/"server.properties"
            template.write_text(offline)
            instance.write_text(offline)
            self.assertFalse(guard("ok",root))
            self.assertFalse(guard(public+"\ncaused by timeout",root))
            self.assertIn("Warning:",warning.getvalue())
            for other in (failed,public+"!",public.replace("Yggdrasil Key Fetcher","Server thread"),
                          public+"\n"+failed,failed+"\n"+public,"prefix "+public):
                self.assertTrue(guard(other,root))
            for f in (instance,template):
                for text in (offline.replace("false","true"),offline.replace("127.0.0.1","0.0.0.0"),
                             offline+"online-mode=true\n",offline+" server-ip=::\n",""):
                    f.write_text(text)
                    self.assertTrue(guard(public,root))
                f.write_text(offline)


def rows(label):
    return (ROOT/f"{label}.txt").read_text(encoding="ascii").splitlines()


class Relay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hold=r.events(rows("hold"),"hold")["paid"]
        cls.settled=r.events(rows("burst"),"burst",cls.hold)["paid"]

    def test_read_without_movement(self):
        for label in r.d.ARMS:
            result=r.events(rows(label),label,self.hold)
            self.assertEqual(result["paid"][:3],(6,0,1))
            self.assertEqual(result["reads"],60 if label=="burst" else 0)
            r.disk(ROOT,label,result["paid"])

    def test_payment_theft(self):
        for src,dst in [(",6,4,2,",",4,4,2,"),(",6,4,2,",",6,0,2,")]:
            data=rows("burst")
            i=next(i for i,s in enumerate(data) if s.startswith("LIVE relay=") and src in s)
            data[i]=data[i].replace(src,dst)
            with self.assertRaises(ValueError): r.events(data,"burst",self.hold)

    def test_observation(self):
        for src,dst in [(" now=OFFLINE "," now=LIVE "),(" winner=4 "," winner=6 "),
                        (" rev=1 "," rev=0 "),(" stock=1,1 "," stock=1,0 ")]:
            data=rows("burst")
            i=next(i for i,s in enumerate(data) if s.startswith("LIVE reply observe=") and src in s)
            data[i]=data[i].replace(src,dst)
            with self.assertRaises(ValueError): r.events(data,"burst",self.hold)

    def test_lost_interval(self):
        for src in ("LIVE unloaded=","LIVE relay=","LIVE depot=","LIVE handler="):
            data=rows("burst")
            del data[next(i for i,s in enumerate(data) if s.startswith(src))]
            with self.assertRaises(ValueError): r.events(data,"burst",self.hold)

    def test_old_west_wakes(self):
        data=rows("idle")
        i=next(i for i,s in enumerate(data) if re.match(r"LIVE move=\d+,0,.*CHUNK",s))
        data[i]=data[i].replace("CHUNK","OPEN")
        with self.assertRaises(ValueError): r.events(data,"idle",self.hold)

    def test_first_payment(self):
        data=rows("hold")
        i=next(i for i,s in enumerate(data) if s.startswith("LIVE signal=") and s.endswith(",4,1"))
        t,_,_=r.numbers(data[i])
        data[i]=f"LIVE signal={t+1},4,1"
        with self.assertRaises(ValueError): r.events(data,"hold")

    def test_no_duplicate(self):
        data=rows("confirm")
        data.insert(-1,next(s for s in rows("burst") if s.startswith("LIVE relay=")))
        with self.assertRaises(ValueError): r.events(data,"confirm",self.settled)
        with self.assertRaises(ValueError): r.disk(ROOT,"confirm",self.hold)

    def test_broken_receipt(self):
        raw=bytearray(gzip.decompress((ROOT/"hold.dat").read_bytes()))
        raw[raw.index(b"CH\x0c\x01")+7]^=1
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"hold.dat"
            f.write_bytes(gzip.compress(raw))
            with self.assertRaisesRegex(ValueError,"receipt"): r.arrays(f)


if __name__=="__main__":
    unittest.main()
