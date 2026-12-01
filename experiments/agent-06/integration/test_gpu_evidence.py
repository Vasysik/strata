"""Unit tests of the audit gate; synthetic dictionaries are NOT GPU evidence."""
import copy
import unittest

from gpu_evidence import validate_gpu


class AuditGate(unittest.TestCase):
    def setUp(self):
        world, plan, tile = "1"*64, "2"*64, "3"*64
        self.digests = dict(albedo="4"*64, roughness="5"*64)
        batches = [
            dict(kind=4, sourceHash=plan, origin=["-10000","-1","0"],
                 count=6, sha256="6"*64, materials={"1":6}),
            dict(kind=10, sourceHash=tile, origin=["-10000","0","0"],
                 count=3, sha256="7"*64, materials={"3":3}),
        ]
        catalog = dict(worldId=world, planHash=plan, tileHashes={"-1,0":tile})
        self.review = dict(expected=dict(world=world), sourceCatalog=catalog,
                           expectedBatches=copy.deepcopy(batches))
        self.audit = dict(gpu=dict(backend="WebGL2",worldId=world,sourceCatalog=copy.deepcopy(catalog),
                                   batches=batches,meshBytes=252,albedoSha256=self.digests["albedo"],
                                   roughnessSha256=self.digests["roughness"]),
                          uv=dict(negativeCases=2,actualOrigins=[
                              dict(origin=batches[0]["origin"],phase=[0,.99,0]),
                              dict(origin=batches[1]["origin"],phase=[0,0,0])]))

    def check(self):
        validate_gpu(self.audit,self.review,self.digests)

    def test_exact(self):
        self.check()

    def test_albedo_and_roughness(self):
        for key in ("albedoSha256","roughnessSha256"):
            with self.subTest(key=key):
                old=self.audit["gpu"][key]
                self.audit["gpu"][key]="9"*64
                with self.assertRaisesRegex(ValueError,"atlas bytes"):
                    self.check()
                self.audit["gpu"][key]=old

    def test_mesh(self):
        self.audit["gpu"]["batches"][0]["sha256"]="9"*64
        with self.assertRaisesRegex(ValueError,"batch bytes"):
            self.check()

    def test_wrong_tiles(self):
        self.audit["gpu"]["sourceCatalog"]["tileHashes"]={}
        with self.assertRaisesRegex(ValueError,"source catalog"):
            self.check()

    def test_negative_uv(self):
        self.audit["uv"]["actualOrigins"][0]["phase"][1]=-.01
        with self.assertRaisesRegex(ValueError,"UV phase"):
            self.check()

    def test_wrong_material_count(self):
        self.audit["gpu"]["batches"][0]["materials"]={"1":5}
        with self.assertRaisesRegex(ValueError,"material counts"):
            self.check()


if __name__=="__main__":
    unittest.main()
