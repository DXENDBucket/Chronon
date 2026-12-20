import unittest
import play248_report as p


class Installed(unittest.TestCase):
    def test_zero(self):
        prefix="true,true,false,8,3,"
        counts="0,0,0,0,0,0,0,0,0,0,0,123,3,0,0,0"
        self.assertEqual(p.status(prefix+counts)["joined"],0)
        for v in ("false,false,false,0,0,","true,true,true,8,3,","true,true,false,7,3,"):
            with self.assertRaisesRegex(Exception,"agent"):
                p.status(v+counts)
        for v in (counts.replace("123","0"),"1"+counts[1:],counts+",0"):
            with self.assertRaises(Exception):p.status(prefix+v)


if __name__=="__main__":unittest.main()
