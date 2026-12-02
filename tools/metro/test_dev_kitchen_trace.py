"""Run with the same five original raw file arguments as bind_dev_kitchen_trace."""
import copy
import json
import sys
import unittest
from pathlib import Path

from bind_dev_kitchen_trace import DESTINATION, DOORS, PARCEL, bind_kitchen, build_sources
from bind_dev_kitchen_trace import service_story, validate_route


class ActualKitchen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        archive, assignments, index, cls.base, cls.overlay = [Path(p).read_bytes() for p in paths]
        cls.world = build_sources(archive, assignments, index)
        cls.output = bind_kitchen(cls.world, cls.base, cls.overlay)
        overlay = json.loads(cls.overlay)
        cls.doors = overlay["portals"]
        cls.solids = json.loads(cls.base)["raw_development_collision_solids"] + (
            overlay["static_overlay"]["raw_development_collision_solids"])
        cls.points = cls.output["route"]["waypoints_xzy_numerator_cm"]

    def test_exact_five_segments_on_one_real_slab(self):
        self.assertEqual(self.output["content_sha256"],
                         "fad51f4105286351b1d4dc99c4c64540db42fedfa6da1a9dc23ae1cc6f225dc1")
        self.assertEqual(self.points[-1], DESTINATION)
        self.assertEqual(self.output["route"]["segment_support_solid_indices"], [0] * 5)
        self.assertEqual(self.output["route"]["requires_open_portals"], DOORS)
        self.assertFalse(self.output["ui_or_runtime_admitted"])

    def test_bytes_fail_closed(self):
        for base, overlay in ((self.base+b"\n",self.overlay), (self.base,self.overlay+b"\n")):
            with self.assertRaises((ValueError, AssertionError)):
                bind_kitchen(self.world, base, overlay)

    def test_each_closed_leaf_obstructs_continuous_route(self):
        for id in DOORS:
            local = copy.deepcopy(self.doors)
            door = next(d for d in local if d["door_id"] == id)
            door["state_payloads"]["open"] = door["state_payloads"]["closed"]
            with self.assertRaisesRegex((ValueError, AssertionError), "open leaf"):
                validate_route(self.points, self.solids, local)

    def test_missing_support_and_embedded_destination_fail(self):
        with self.assertRaisesRegex((ValueError, AssertionError), "route support"):
            validate_route(self.points, self.solids[1:], self.doors)
        with self.assertRaisesRegex((ValueError, AssertionError), "obstructed fixed route"):
            validate_route(self.points[:-1]+[[-97060000000,*DESTINATION[1:]]],
                           self.solids, self.doors)

    def test_survey_and_civic_not_built(self):
        model = self.world.load(PARCEL)
        trace = service_story(model)
        self.assertEqual([r["status"] for r in trace["relations"]], [
            "survey_only_no_confirmed_pipe_or_heat_source",
            "modeled_civic_assembly_no_shelter_or_link_inferred"])
        model["engineering_reviews"][0]["physics_accepted"] = True
        with self.assertRaisesRegex((ValueError, AssertionError), "unqualified workshop survey"):
            service_story(model)


if __name__ == "__main__":
    paths = sys.argv[1:]
    unittest.main(argv=[sys.argv[0]])
