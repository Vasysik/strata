"""Tests against exact HEN3 sources, with explicit design-brief failures."""
import argparse
import unittest
from pathlib import Path
from export_dev_house_dimension_audit import assess_next_profile, build, sha

class ActualDimensionAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out=build(*INPUTS)

    def test_exact_pins_and_measured_dimensions(self):
        self.assertEqual(sha(self.out),'b8a94dd41e0478818aa8bf77c9755bdeab74fc82d52b4f469403123e0f0655a0')
        h=self.out['houses']
        self.assertEqual([x['envelope_cm'] for x in h],[[1191,778],[1587,773],[1587,980]])
        self.assertEqual([x['top_of_roof_above_entry_cm'] for x in h],[850,1410,1410])
        self.assertEqual([x['clear_structural_soffit_cm'] for x in h],
                         [[270,270,280],[270,270,270,270,280],[270,270,270,270,280]])
        self.assertEqual([x['room_areas_by_floor_cm2']['0']['kitchen'] for x in h],[75831,103272,147626])

    def test_rejects_bigger_layout_on_each_actual_geometry(self):
        for h in self.out['houses']:
            reason=h['profile_gate']
            self.assertEqual(reason['status'],'REJECT_LAYOUT_WITHOUT_MUTATING_SOURCE')
            self.assertEqual({t['code'] for t in reason['reasons']},
                {'INSUFFICIENT_SOURCE_DEPTH','INSUFFICIENT_DWELLINGS_PER_SECTION_FLOOR','NO_SECOND_SOURCE_BOUND_SECTION'})
            self.assertFalse(reason['edit_scale'])
            self.assertEqual(assess_next_profile(h,'compact-single-core')['status'],
                             'RETAIN_EXISTING_GEOMETRY_NOT_A_FULL_BLOCK')
        self.assertFalse(self.out['original_bytes_replaced'])

    def test_dimension_screen_is_not_admission(self):
        sandbox={'envelope_cm':[3900,1200],'modeled_core_count':2,'max_modeled_units_per_floor':4}
        self.assertEqual(assess_next_profile(sandbox,'two-bank-multisection-panel-block')['status'],
                         'DIMENSION_SCREEN_ONLY_NEEDS_NEW_GEOMETRY_PROOF')
        with self.assertRaisesRegex(ValueError,'unknown requested housing topology'):
            assess_next_profile(sandbox,'scaled-existing-house')

    def test_source_pins_reject_mutation(self):
        for i in range(len(INPUTS)):
            fake=list(INPUTS)
            fake[i]+=b'\n'
            with self.assertRaises(ValueError):
                build(*fake)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','assignments','cohort_index'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    INPUTS=[getattr(a,k).read_bytes() for k in ('archive','assignments','cohort_index')]
    unittest.main(argv=[__file__],verbosity=2)
