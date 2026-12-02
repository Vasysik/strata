# West–east fictional metro feasibility screen

**Rejected: no admissible metro or station pair in this source scenario.** The selected comparison is between existing district anchors with authenticated proposal approaches at the shared boundary; anchors are not built station sites. Nothing here changes the world, terrain, collision, routing, or the playable release.

Run with Python 3 and the original #47 archive (SHA-256 `1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17`):

```sh
python tools/metro/audit_dev_metro_seam.py /path/to/actual-47.zip
python tools/metro/test_dev_metro_seam.py /path/to/actual-47.zip
```

## Catchments and alternatives

- West district 1 and east district 0, epoch 5, use the actual road-mouth anchors behind the two boundary approaches. Shortest path on same-epoch streets and the source lot connection determines the 300 m catchment. West has 73 housing, 6 public and 7 workshop lots; east has 81 housing lots and no public/workshop destinations inside that cutoff. The report retains lot IDs and capacities in raw source units; neither capacity nor district demand means occupants, passengers, or a west–east commute.
- The two original surface proposal arms join at the authenticated shared gate. Their combined length is 2.58994 km. Original terrain comparison at 1 m or finer, five offsets across a 5 m strip, finds 110‰ maximum sampled center grade and 832 of 13,085 wet/flood-flagged samples (none on center). This is an independently sampled proposal, not proof of an existing road, bus service, rail alignment or a continuous dry engineering envelope.
- A separate 1.90262 km straight corridor tests only a hypothetical linear crown 10 m below terrain at both ends (diagnostic assumption, not a normative depth). At up to 10 m intervals and over a 7 m strip: line grade 17‰, sampled overburden −19.30 to +35.31 m, 254 of 960 wet/flood-flagged samples. The profile breaches the ground despite its grade being below the existing organic planner's rail comparator (35‰). These wet flags are surface evidence, not groundwater levels.

## Evidence needed before an actual candidate

Signed occupied catchment and directed travel records by epoch; source-defined station areas and named service/transfer roles; an independently costed surface alternative on comparable demand; a supported terrain and engineering design including water/ground and station access/egress. Only then derive actual geometry and collision from matching records. No automatic inference from housing deficit, no generated rails by visual proximity, and no claim that every possible alternative profile is infeasible.

[Original organic planner rail comparator](https://github.com/Vasysik/strata/blob/1ff6e77ad485a3d9fae6f1e2a154e15536ecf074/crates/strata-history/src/organic.rs).
