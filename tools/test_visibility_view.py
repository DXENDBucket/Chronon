import json
import unittest
import visibility_view as v


class VisibilityPage(unittest.TestCase):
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
                    for a in r["detail"].values():
                        self.assertGreaterEqual(min(a),0)
                        self.assertTrue(all(x>=y for x,y in zip(r["times"],a)))
        for group,entries in data["213"]["receipts"].items():
            self.assertEqual(len(entries),24)
            for step,count,inside,elapsed in entries:
                self.assertEqual(count,max(0,320-4*((step+7)//8)))
                self.assertIn(inside,(0,1))
                self.assertGreater(elapsed,0)
        self.assertEqual(data["213"]["rows"]["0O/2"]["count"],([512]+[0]*7)*16)
        self.assertEqual(data["212I"]["rows"]["1G/2"]["count"],[128]*128)
        self.assertEqual(data["207"]["rows"]["0B/2"]["count"],[0]*128)
        self.assertEqual(data["211"]["rows"]["0W/8192"]["count"],[4]*128)
        self.assertEqual(data["211"]["rows"]["0D/unknown"]["count"],[16384]*128)


if __name__=="__main__":
    unittest.main()
