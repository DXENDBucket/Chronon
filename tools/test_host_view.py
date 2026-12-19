import json
import unittest
import host_view as v


class HostPage(unittest.TestCase):
    def test_generated(self):
        page=v.render()
        self.assertEqual(page,v.PAGE.read_bytes())
        data=json.loads(page.decode().split("const data=",1)[1].split(";\n",1)[0])
        for key,scene in data.items():
            with self.subTest(key=key):
                self.assertEqual(len(scene["rows"]),scene["groups"]*len(scene["arms"])*len(scene["phases"]))
                for r in scene["rows"].values():
                    self.assertEqual(len(r["times"]),128)
                    self.assertEqual(len(r["count"]),128)
                    self.assertGreaterEqual(min(r["work"]),0)
                    self.assertTrue(all(a>=b for a,b in zip(r["times"],r["work"])))
        self.assertEqual(data["206"]["rows"]["0O/2"]["count"],([18816]+[0]*7)*16)
        self.assertEqual(data["204"]["rows"]["1D/8192"]["count"],[0]*128)
        self.assertEqual(data["204"]["rows"]["1D/unknown"]["count"],[16384]*128)


if __name__=="__main__":
    unittest.main()
