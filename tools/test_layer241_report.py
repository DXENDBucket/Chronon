from collections import defaultdict
import unittest
import layer241_report as q


class Layer(unittest.TestCase):
    def test_window(self):
        data=[
            "1,10,state,0,0,0,0,4,3,0","1,11,dependency,5,0,32,-3,4,1,11",
            "2,20,sample,0,0,0,0,4,1,0","3,30,sample,0,0,0,0,4,1,1",
            "3,40,continuation,0,0,0,0,4,1,1","3,45,submit,0,0,0,0,4,1,1",
            "8,87,state,0,0,0,0,4,1,-1"]
        t=defaultdict(list)
        self.assertEqual(list(q.observe(t,"test",data)),[data[0],data[-1]])
        v=t["dependencies"][0]
        self.assertEqual((v["future_min_ns"],v["future_max_ns"],v["submit_to_run_ns"]),(1,20,42))
        with self.assertRaisesRegex(Exception,"early submit"):
            list(q.observe(t,"test",data[:4]+data[5:]))
        with self.assertRaisesRegex(Exception,"unreleased waits"):
            list(q.observe(t,"test",data[:-1]))


if __name__=="__main__":
    unittest.main()
