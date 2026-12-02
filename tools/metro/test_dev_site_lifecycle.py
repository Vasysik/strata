"""Run with the original GH artifact, western Rust TSV and exact ensemble index."""
import json
from pathlib import Path
import random
import sys
import unittest

from export_dev_site_lifecycle import build_sources, digest, encode, POLICY, validate_graph


DATA = tuple(Path(p).read_bytes() for p in sys.argv[1:])
assert len(DATA) == 3
sys.argv[1:] = []


class LifecycleTest(unittest.TestCase):
    def test_exact_inputs_and_order(self):
        a = build_sources(*DATA)
        b = build_sources(*DATA)
        self.assertEqual(len(a.ids), 37)
        order = list(a.ids)
        random.Random(17).shuffle(order)
        for i in order:
            self.assertEqual(encode(a.load(i)), encode(b.load(i)))
        self.assertEqual(encode(a.summary()), encode(b.summary()))
        self.assertEqual(a.contraction, 6)

    def test_provenance_relationships_and_effects(self):
        w = build_sources(*DATA)
        for p in w.ids:
            r = w.load(p)
            all_events = validate_graph(r["events"])
            local = [all_events[i] for i in r["local_event_ids"]]
            self.assertEqual(local[0]["data"]["assignment_id"], w.by_id[p][1])
            self.assertEqual(local[0]["provenance"], "observed_planning_record")
            self.assertTrue(all(x["provenance"] == "fictional_dev_simulation" for x in local[1:]))
            self.assertFalse(r["geometry_supplied"] or r["physics_accepted"])
            for review in r["engineering_reviews"]:
                self.assertIn(review["cause_event_id"], all_events)
                self.assertFalse(review["physics_accepted"] or review["geometry_supplied"])
            for trace in r["discoverable_traces"]:
                self.assertIn(trace["event_id"], r["local_event_ids"])
                self.assertFalse(trace["place"]["resolved_in_mesh"])
                self.assertEqual(trace["place"]["source_entrance_xz_cm"], w.anchor[p])
        tower = w.load("6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f")
        linked = [x for x in tower["engineering_reviews"] if x["related_parcel_id"]]
        self.assertTrue(linked)
        self.assertIn("existing_building_capacity_review", [x["kind"] for x in tower["engineering_reviews"]])

    def test_seed_policy_and_source(self):
        w = build_sources(*DATA)
        x = build_sources(*DATA, seed=39)
        def vacants(world):
            return {i for i in world.ids if any(e["parcel_id"] == i and e["kind"] == "modeled_partial_vacancy"
                    for e in world.load(i)["events"])}
        self.assertNotEqual(vacants(w), vacants(x))
        self.assertEqual(w.source, x.source)
        self.assertNotEqual(w.revision, x.revision)
        quiet = build_sources(*DATA, policy={**POLICY, "contraction_permille": 950})
        self.assertIsNone(quiet.contraction)
        self.assertFalse(vacants(quiet))
        for index in range(len(DATA)):
            tampered = list(DATA)
            tampered[index] += b"\n"
            with self.assertRaisesRegex(ValueError, "source pin"):
                build_sources(*tampered)
        p = w.ids[0]
        r = w.load(p)
        with self.assertRaisesRegex(ValueError, "outside"):
            w.load("0"*64)
        r["events"].clear()
        self.assertTrue(w.load(p)["events"])

    def test_missing_and_disconnected_reject(self):
        r = build_sources(*DATA)
        sample = r.load(r.ids[0])["events"]
        with self.assertRaisesRegex(ValueError, "missing"):
            validate_graph(sample[1:])
        m = {k:v for k,v in sample[-1].items() if k != "id"}
        m["parents"] = []
        m["id"] = digest("event", m)
        with self.assertRaisesRegex(ValueError, "disconnected"):
            validate_graph(sample[:-1] + [m])


if __name__ == "__main__":
    unittest.main(verbosity=2)
