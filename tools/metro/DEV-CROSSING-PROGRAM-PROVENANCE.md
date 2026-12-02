# Public program and travel need for the West crossing

Actual fictional planning audit only. [A04 planner](https://github.com/Vasysik/strata/blob/1ff6e77ad485a3d9fae6f1e2a154e15536ecf074/crates/strata-history/src/organic.rs)
sets an epoch-3 **town public-capacity target** at `population_target / 4`.
Its 60-unit public lot has no allocated service function, staff shift,
destination, visitation schedule, or actually open portal. Neither a public
capacity shortfall nor a road touching both lots implies cross-street demand.

Exact pair `68cd6c29…` and `f9b33a65…` on street `8b7844b5…`: town 1,
epoch 3, 6,516 modeled housed of 6,516 target, workshop capacity 832, and
public capacity 900 of the 1,629 target. The two successive allocations add
60 capacity each; they are not 60 people, visitors, or cross-street trips.
The economy forecast's 8,460 extraction-job proxy and 2,837 service-job
proxy are not individual job placements. The [#47 TSV producer](https://github.com/Vasysik/strata/blob/e28a8564a57dd2156aad17b3db4c0bd7a6e5199c/tools/metro/hq_metro.rs)
exports macro economy/town snapshots, physical road and lot reservations,
and geographic gates/possible approaches, not a local service-trip ledger.
The town-specific end-point coordinates are native lot mouths, not
acknowledged, physically open portals.

## Same-endpoint counterfactual

| Option | Plan length between native lot mouths | Geometry evidence |
| --- | ---: | --- |
| Direct at grade | 20.00 m | Source dry, 1.20 m strip; 1.29 m elevation difference; endpoint mean slope 6.45%, not the local maximum. |
| Turned underpass | 39.50 m | Unbuilt reservation; from higher mouth down 4.45 m to proposed floor and back up 3.16 m to lower mouth. Proposed 27/19 stair risers, not as-built. Straight reservation does not fit. |

Grade has no observed traffic, signal delay, protection, pedestrian usability,
accessible-slope compliance, or tested traversal here. The underpass has
no established safety, waiting-time or service benefit to offset the extra plan
distance, ascent and construction/maintenance. Do not select either design
as sufficient based solely on these distances. Decision:
`BLOCKED_NO_ATTESTED_CROSSING_NEED`. No tunnel or shop/school assignment
can be inferred from these exact inputs.

## Next generator data, before any tunnel reservation

Make this a separate opt-in successor keyed by planning and nature context.
Keep the existing source IDs and full causal commitments. Do not synthesize
fields by renaming lot capacity, choosing uses arbitrarily to justify a
passage, or assigning a default traffic volume when input is absent.

1. `PublicProgramEpisode`: source lot/assignment, epoch, specific service,
   observed modeled shortfall and catchment path IDs that caused the
   allocation, pinned allocation policy/seed, capacity with units and time
   window, active/dormant status, actual exterior portal IDs and accessible
   attachment nodes. A lot lacking service-specific input remains unassigned.
2. `DirectedWalkDemand`: bounded origin-and-destination portal IDs, scenario
   epoch/time window, trip units and count/range, service band and evidence
   class, origin allocation/schedule commitment, route alternatives on
   exact graph, and mode. Deterministic sources may be cohort placements,
   destinations and explicit service schedules, never bare town totals.
   Reorders must produce identical output; anonymous aggregate counts suffice.
3. `GradeCounterfactual`: same endpoints and demanded schedule, matched at-grade
   and separated routes, vehicle conflict/delay distributions if modeled,
   continuous accessibility and maintenance/construction cost indicators.
   Keep modeled quantities and uncertainty visible. Straight, protected grade,
   and no-build must remain actual alternatives. Reject if a paired record is
   missing, inconsistent, or fails to show a robust benefit.
4. Landscape/engineering admission is independent: exact source-supported
   surface, authenticated cut-and-roof, active access and physical corridor,
   water/geology, utilities and an ordinary player route. Missing source
   values never become permission to excavate. Store a stable typed reason
   instead of building a decorative tunnel.

No actual city infrastructure, geometry, runtime, or release was touched.

## Reproduce

Use the original #47 archive and native west assignments, and [the exact
City survey](https://github.com/Vasysik/strata/blob/9a75538c9bcc9842f03099b1487876744e70c1cb/tools/metro/west-pedestrian-underpass-survey.json)
as no-LF canonical bytes. The script pins and cross-checks the native TSV,
matched lot allocations, road identity, town/economy frame, and source
terrain comparison. Run:

    python3 tools/metro/audit_dev_pedestrian_program.py SOURCE47.zip WEST_ASSIGNMENTS.tsv CITY_SURVEY.json --verify-tamper

Exact stdout SHA-256 with one LF:
`8c1824a2df5f4be959ae9e5ab54fe64a9f499ce862af1b31218876deeeba9ef3`.
Three independent one-byte source mutations are rejected.
