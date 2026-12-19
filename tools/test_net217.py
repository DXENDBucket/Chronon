import unittest

import net217_report as r


class NetTests(unittest.TestCase):
    @staticmethod
    def branch(mode,stage):
        return r.read(r.d.EXP/"runs"/("0"+mode+".csv.gz"))[stage*128:stage*128+128]

    def test_intermediate_cannot_be_copied(self):
        rows=self.branch("T",9)
        r.audit(rows,"T",9)
        self.assertNotEqual(rows[1]["v1"],rows[1]["v17"])
        rows[1]["v1"]=rows[1]["v17"]
        with self.assertRaisesRegex(ValueError,"intermediate"): r.audit(rows,"T",9)

    def test_net_delta_is_not_one_write(self):
        old,new=self.branch("W",10),self.branch("B",10)
        r.audit(old,"W",10)
        r.audit(new,"B",10)
        r.compare(old,new,"B",r.FIELDS+("route",))
        self.assertEqual((old[1]["reads"],new[1]["reads"],new[1]["edits"]),(4,4,32))
        self.assertEqual((old[1]["visits"],new[1]["visits"]),(16384,0))
        old[1]["revokes"]=0
        with self.assertRaisesRegex(ValueError,"invalidation"): r.audit(old,"W",10)

    def test_zero_net_must_still_move(self):
        rows=self.branch("W",17)
        r.audit(rows,"W",17)
        self.assertEqual(rows[1]["v1"],rows[1]["v17"])
        self.assertEqual((rows[1]["edits"],rows[1]["reads"],rows[1]["revokes"]),(16384,2048,0))
        rows[1]["route"]=0
        with self.assertRaisesRegex(ValueError,"route"): r.audit(rows,"W",17)

    def test_large_tail_scalar_witness(self):
        # One full 1,048,576-result scalar fold with a non-periodic second element.
        sample=self.branch("T",19)[0]
        h=proof=0
        for i in range(1<<20):
            x=sample["v"+str(i if i<18 else 2+(i-2)%16)]
            h=(h*1000003+x+i)&r.MASK
            proof=(((proof<<7)|(proof>>57))^x)&r.MASK
        self.assertEqual((r.signed(h),r.signed(proof)),(sample["answer"],sample["proof"]))
        self.assertEqual(sample["callbacks"],1<<20)

    def test_omitted_partial_block(self):
        rows=self.branch("T",18)
        r.audit(rows,"T",18)
        rows[1]["answer"]+=1
        with self.assertRaisesRegex(ValueError,"result"): r.audit(rows,"T",18)


if __name__=="__main__":
    unittest.main()
