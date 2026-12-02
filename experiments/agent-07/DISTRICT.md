# District collision windows (development successor, AS07 v2)

A07 uses the **same controller, sweep, C1 building validation and terrain triangles**
as the accepted 004 runtime. This local transfer extension does not define a
new canonical record, generator, CityId or WorldId. No 004 producer inputs change.
A10 remains the only composed game; this module is a runtime dependency, not a viewer.

```js
const sim = await createScenePhysics();
sim.loadDistrict(window, audit.sourceCatalog);
const s = sim.advance(ns, input);
const status = sim.streamStatus(); // { revision, blocked, preparedRevision }
// Stage the actual inactive GPU buffers first:
const {generation, audit:nextAudit} = await renderer.prepareScene(renderSpec, {
  generation:nextWindow.revision, expectedCatalog, signal
});
sim.prepareDistrict(nextWindow, nextAudit.sourceCatalog);
// A10: pause simulation and publish at one synchronous tick boundary.
sim.validateDistrict(generation); // if rejected, abort both inactive windows
renderer.commitScene(generation);
sim.commitDistrict(generation);
// A03/A05 commit/retire their provider tokens only after both succeeded.
```

Window fields: existing worldId, origin, horizontalLimit, verticalLimit, spawn,
finalEpoch, plus positive monotonically increasing u32 revision, plans:[{plan,
colliders}] using **the existing v1 DTOs**, and tiles:[existing type10 DTO].
0..64 complete plans; <=65536 colliders/components and <=8192 portals in total;
1..64 terrain tiles; total packet <=32MiB. Layer 0 natural or layer 1 engineered,
both actual finalEpoch (as in 004 type10 exports). One authoritative selected
surface per chunk; no natural fallback for missing engineered grade.
Same-world plan and tile hashes are exact; A02 catalog is
{worldId,planHashes:[all actual unique uploaded plan hashes],tileHashes:{'cx,cz':hash}}.
Exact plan and tile sets are mandatory in the JS adapter; Rust verifies source
hash equality, matching component/collider bounds, global unique IDs, full plan
tile footprint and exact shared sample seams. A01/A03/A05 still own canonical
verification and complete active-window coverage. A07 cannot authenticate asserted
hashes or detect a producer omitting both visible and collision geometry.

AS07 v2 layout: same v1 header through finalEpoch; then revision:u32,
plan_count:u32, repeated existing v1 plan+component+collider+portal section,
then existing v1 tile section. All little endian. Old packScene/load/AS07 v1
are retained. Legacy a07_scene_commit accepts v1 only; separate
a07_district_commit(0 load / 1 replace) accepts v2, reuses Rust staging.
New a07_district_revision/blocked and prepare/validate/commit_prepared/abort exports;
snapshot shape unchanged. One inactive window max in the WASM instance. Stale
or aborted generations cannot be replayed. A matching commit consumes pending
state, and checks current player again. Wrong token leaves pending state intact.
District Scene.plan_hash is ZERO (no fabricated hash); use verified plan catalog.

Replace does not spawn or change position, velocity, camera, stance, fixed tick
accumulator, yaw/pitch or event FIFO. Reject stale revision, different world,
frame, epoch, initial anchor or changed overlapping tile hash, removal/addition
of a plan within 1m horizontal halo, current body intersection, lost current
coverage or changed grounded support. Failure leaves old scene intact. A10 must coordinate the actual renderer swap with collision swap on the same
thread, using A02 #38 prepareScene/commitScene/abortScene and A07
prepareDistrict/validateDistrict/commitDistrict/abortDistrict. Validate A07
at the commit boundary BEFORE renderer.commitScene; commit A07 immediately
after the synchronous renderer commit, without yielding or advancing ticks.
If prepare or validation rejects, abort both inactive windows. If the
renderer commit fails, abort pending A07 and suspend gameplay until the
renderer confirms its old active window; never continue on mismatch.
An unexpected failure after renderer commit is fatal until a coordinated
reload. No pose setter. Immediate replaceDistrict remains for simple
single-consumer diagnostics. Do not copy CPU hashes as a live GPU receipt.
The current frame remains fixed within +/-10km local bounds; rebase is a
separate future contract. Full plans are retained while near player; fine
interior subdivision is not implemented. Future plan closure must include
all canonical colliders for all geometry in a window, not merely visible faces.

Before publishing each fixed tick, simulate on a clone and require all chunks
covering the swept XZ rectangle plus 1m conservative halo. If not, leave feet
and tick unchanged, discard elapsed backlog, set blocked=true, request adjacent
window from A10. No invisible canonical collider, no teleport, no recovery for
streaming, no physics advance into unloaded terrain. Normal explicit recovery
remains counted, and cannot cross missing coverage. World updates are bounded
synchronous rebuilds (worker prefetch and performance measurements still needed).
The same player instance survives every window switch.

Regression: exact 004 artifact 15550447795, approved A07 artifact 15551618915,
prior actual A02 GPU receipt 15554455629. Replay 544 points with actual staged
subsets of 4 frozen tiles and the frozen building loaded only near the player,
then unloaded on return. Compare old AS07 packet bytes and actual v1/v2 route
bytes against the accepted binary in each JS engine. Native and Node/Chromium
also match original approved trace byte for byte; cross-engine floating
coordinates use the existing 0.0001m parity tolerance, all categorical fields
and tick/checkpoint order exact. Native and real Chromium/Firefox use same source.
Prior receipt subset is regression provenance, **not** a fresh GPU streaming
audit. Unit geometry is clearly separate from actual-world acceptance.
No successor generation until A00/A01/owner agree; multi-building actual data,
renderer streaming, full composed game, performance and 30-minute play remain open.
