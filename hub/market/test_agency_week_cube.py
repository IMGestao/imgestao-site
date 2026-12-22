import unittest
from collections import Counter
from hub.market.agency_week_cube import aggregate_margins, cell_key
from hub.market import agency_week_gold as g

class CubeTests(unittest.TestCase):
    def test_overlapping_agencies_preserve_unique_news(self):
        cells=Counter({(1,("ap","reuters"),"politics","no_candidate"):2,
                       (2,("afp",),"sport","review"):3})
        report=aggregate_margins(cells)
        self.assertEqual(report["total"],5)
        self.assertEqual(report["agencies"],{"ap":2,"reuters":2,"afp":3})
        self.assertEqual(report["statuses"]["review"],3)
        self.assertEqual(report["days"],{1:2,2:3})
    def test_invalid_cube_rejected(self):
        for key,count in [((1,("unknown",),"politics","review"),1),((8,("ap",),"politics","review"),1),((1,("ap",),"politics","review"),0)]:
            with self.assertRaises(ValueError):
                aggregate_margins({key:count})
    def test_cell_only_contains_dimensions(self):
        source={"agencies":["ap"],"title":"Election coverage","description":"","url":"https://example.com"}
        result={"agencies":["ap"],"category":"politics","strategic":{k:{"status":"not_candidate"} for k in g.STRATEGIC}}
        self.assertEqual(cell_key(result,source,1),(1,("ap",),"politics","no_candidate"))

if __name__=="__main__":
    unittest.main()
