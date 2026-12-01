"""Synthetic DTOs for rejection tests only; never used as S1 producer inputs."""
from copy import deepcopy
import unittest
from s1_provenance import require_exact_terrain

class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.a={"chunk":[-1,0],"sourceHash":"1"*64,"heights":[0]*121,"stepCm":1000}
        self.b={**self.a,"chunk":[0,0],"sourceHash":"2"*64}
        self.p={"worldId":"3"*64,"plan":{"sourceHash":"4"*64},"tiles":[self.a,self.b]}
        self.n={"tiles":deepcopy([self.b,self.a])}
        self.c={"worldId":self.p["worldId"],"planHash":self.p["plan"]["sourceHash"],
                "tileHashes":{"-1,0":"1"*64,"0,0":"2"*64}}
        self.h={"engineered_tiles":[{"chunk":[-1,0],"surface":[0]*121,"step_cm":1000}]}
    def check(self):
        return require_exact_terrain(self.p,self.n,self.c,self.h)
    def test_equal_reordered(self):
        self.assertEqual(self.check(),self.c["tileHashes"])
    def test_extra_renderer_tile(self):
        self.n["tiles"].pop()
        with self.assertRaises(ValueError): self.check()
    def test_missing_renderer_tile(self):
        self.p["tiles"].pop()
        with self.assertRaises(ValueError): self.check()
    def test_changed_heights_same_hash(self):
        self.n["tiles"][0]["heights"][0]=1
        with self.assertRaises(ValueError): self.check()
    def test_duplicate_chunk(self):
        self.p["tiles"].append(deepcopy(self.a))
        with self.assertRaises(ValueError): self.check()
    def test_duplicate_hash(self):
        self.b["sourceHash"]=self.a["sourceHash"]
        with self.assertRaises(ValueError): self.check()
    def test_wrong_catalog_world(self):
        self.c["worldId"]="5"*64
        with self.assertRaises(ValueError): self.check()
    def test_wrong_catalog_plan(self):
        self.c["planHash"]="5"*64
        with self.assertRaises(ValueError): self.check()
    def test_wrong_catalog_tile(self):
        self.c["tileHashes"]["0,0"]="5"*64
        with self.assertRaises(ValueError): self.check()
    def test_wrong_handoff(self):
        self.h["engineered_tiles"][0]["surface"][0]=1
        with self.assertRaises(ValueError): self.check()
    def test_duplicate_handoff(self):
        self.h["engineered_tiles"]*=2
        with self.assertRaises(ValueError): self.check()
    def test_empty_handoff(self):
        self.h["engineered_tiles"].clear()
        with self.assertRaises(ValueError): self.check()

if __name__=="__main__":
    unittest.main()
