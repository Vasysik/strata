"""Actual fixture tests. Arguments: ZIP west TSV ensemble index heavy JSON overlay JSON."""
import copy
import json
from pathlib import Path
import sys
import unittest

from bind_dev_room_activity import generate, clear_path, build_sources


class RealRoomActivity(unittest.TestCase):
    def setUp(self):
        self.payload = generate(world, base_raw, overlay_raw)

    def test_exact_on_real_rooms_only(self):
        self.assertEqual(self.payload["content_sha256"],
            "94abb0bca5edef9ef3515d390df9835d2bef2386d695d9d5463908e43a7557c6")
        self.assertEqual([(c["location"]["room_id"], c["location"]["fixture_overlay_index"])
                          for c in self.payload["cues"]], [("00A-bedroom",12),("00A-living",7)])
        for c in self.payload["cues"]:
            self.assertFalse(c["adds_collision"] or c["adds_mesh"])
            self.assertFalse(c["inspect"]["persistent_write"] or c["inspect"]["consumable"])
            self.assertTrue(c["inspect"]["requires_same_room_residency"])
            self.assertIsNone(c["era"]["calendar_year"])
            self.assertEqual(c["route"]["support_indices"], [0]*5)

    def test_missing_prior_occupancy_rejects_inspection(self):
        source = world

        class Unoccupied:
            by_id = source.by_id
            def load(self, parcel):
                j = source.load(parcel)
                j["events"] = [e for e in j["events"] if e["kind"] != "move_in"]
                return j

        with self.assertRaises((ValueError, AssertionError)):
            generate(Unoccupied(), base_raw, overlay_raw)

    def test_geometry_tamper_rejected(self):
        for a,b in [(base_raw+b"\n",overlay_raw),(base_raw,overlay_raw+b"\n")]:
            with self.assertRaisesRegex((ValueError,AssertionError), "unverified room"):
                generate(world,a,b)

    def test_both_required_doors_gate_both_room_routes(self):
        a,b = map(json.loads,(base_raw,overlay_raw))
        solids = a["raw_development_collision_solids"] + (
            b["static_overlay"]["raw_development_collision_solids"])
        for c in self.payload["cues"]:
            r = c["route"]
            for id in r["requires_open_portals"]:
                portals = copy.deepcopy(b["portals"])
                p = next(p for p in portals if p["door_id"] == id)
                p["state_payloads"]["open"] = p["state_payloads"]["closed"]
                with self.assertRaisesRegex((ValueError,AssertionError),"open leaf"):
                    clear_path(r["points_xzy_numerator_cm"],solids,portals,r["requires_open_portals"])


if __name__ == "__main__":
    archive, assignments, index, base_raw, overlay_raw = [Path(p).read_bytes() for p in sys.argv[1:]]
    world = build_sources(archive,assignments,index)
    unittest.main(argv=[sys.argv[0]])
