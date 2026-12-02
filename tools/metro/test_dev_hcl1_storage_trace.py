"""Run against the five exact HCL1 geometry/route files, as for the binder."""
import json
from pathlib import Path
import sys
import unittest

from bind_dev_hcl1_storage_trace import bind, standing, verify_browser


class ActualStorageTrace(unittest.TestCase):
    def test_exact(self):
        r = bind(*inputs)
        self.assertEqual(r["content_sha256"],
            "4028d286330aef4997b25a3603a402e676da4c16d1866c257bd72b10d18b4a72")
        self.assertEqual(r["location"]["anchor_xzy_cm"], [-89455,51250,76540])
        self.assertEqual(r["location"]["support_solid_index"], 0)
        self.assertFalse(r["ui_or_runtime_admitted"])

    def test_each_raw_source_is_immutable(self):
        for i in range(len(inputs)):
            bad = inputs[:]
            bad[i] += b"\n"
            with self.assertRaisesRegex(ValueError, "unverified"):
                bind(*bad)

    def test_cannot_stand_inside_bench(self):
        lower,upper = map(json.loads,inputs[1:3])
        with self.assertRaisesRegex(ValueError,"blocked standing volume"):
            standing(lower,upper,[-89590,50820,76540])

    def test_wrong_floor_or_missing_cut_invalidates_browser_reach(self):
        for modification in ({"feet":[-89437,76800,51250]}, {}):
            j = json.loads(inputs[3])
            j["cellar"].update(modification)
            if not modification:
                j["cellar"]["engine"]["cutActive"] = False
            with self.assertRaisesRegex(ValueError, "cellar not reached"):
                verify_browser(j,"firefox",76540,[-89455,51250,76540])


if __name__ == "__main__":
    inputs = [Path(p).read_bytes() for p in sys.argv[1:]]
    unittest.main(argv=[sys.argv[0]])
