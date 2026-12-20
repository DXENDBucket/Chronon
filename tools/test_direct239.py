import subprocess
import tempfile
import unittest
from collections import defaultdict
import direct239_runs as d
import direct239_report as replay


class Contract(unittest.TestCase):
    def test_winner(self):
        # Old A at the head, then fresh B, then the newer withdrawal of A.
        def event(k,ticket,last,step,order,opened,removed=0,polls=0,effect=0):
            return dict(event=k,id=ticket,last=last,step=step,dispatch=order,open=opened,
                        removed=removed,polls=polls,effect=effect,pos=int(ticket==2))
        trace=[event(0,1,1,1,0,1),event(0,2,2,2,1,1),event(0,3,3,2,1,2),
               event(1,1,3,2,2,2,1,2,2),event(1,2,2,2,3,1,1,1,2),
               event(1,3,3,2,4,1,-1,1,0),event(2,3,0,3,4,0,0,4)]
        tables=defaultdict(list)
        replay.tickets(tables,"test",trace,[],[])
        self.assertEqual([r["id"] for r in tables["witness"]],[1,2,3])
        trace[5]["effect"]=1
        with self.assertRaisesRegex(Exception,"effect without removal"):
            replay.tickets(tables,"test",trace,[],[])

    def test_jdk(self):
        with tempfile.TemporaryDirectory() as tmp:
            flag="--add-exports=java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED"
            subprocess.run([d.lab.BIN/"javac",flag,"-encoding","UTF-8","-d",tmp,d.JAVA,
                            d.EXP/"Contract.java"],check=True)
            def events(mode):
                return subprocess.check_output([d.lab.BIN/"java",flag,"-cp",tmp,"-Ddirect239="+mode,
                                               "chronon.live.Contract"],text=True)
            baseline=events("false")
            self.assertIn("RejectedExecutionException",baseline)
            self.assertEqual(baseline,events("true"))


if __name__=="__main__":
    unittest.main()
