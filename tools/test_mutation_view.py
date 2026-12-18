import unittest

import mutation_view as chart


class Explorer(unittest.TestCase):
    def test_cells(self):
        data=chart.dataset()
        self.assertEqual(len(data["166"][512]),15)
        self.assertEqual(len(data["168"]),47)
        self.assertEqual(set(data["171"]),{1024,1032})
        for _,arms in data["168"].items():
            self.assertEqual({row[0][-1] for row in arms},{"C","P"})
        pages=chart.render()
        self.assertTrue(b"@DATA@" not in pages and b"https://" not in pages)
        self.assertEqual(pages,(chart.ROOT/"docs/mutation.html").read_bytes())


if __name__=="__main__":
    unittest.main()
