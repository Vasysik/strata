//! Bounded same-world collision windows. No generation or alternate physics.
use super::*;

// Includes the standing AABB radius, SKIN and worst-case one-tick swept
// horizontal travel (including a falling body sliding on a slope).
const HALO: f64 = 1.0;
const MAX_TILES: usize = 64;
const MAX_PLANS: usize = 64;

pub struct DistrictInput {
    pub world: Id,
    pub render_world: Id,
    pub frame: Frame,
    pub spawn: Cm,
    pub final_epoch: u32,
    pub revision: u32,
    pub plans: Vec<PlanInput>,
    pub tiles: Vec<TileInput>,
}

pub(super) struct Coverage {
    revision: u32,
    epoch: u32,
    spawn: Cm,
    terrain_world: Id,
    chunks: BTreeMap<[i64; 2], Id>,
    plans: BTreeMap<Id, (V, V)>,
}

struct Geometry {
    world: World,
    zones: Vec<Zone>,
    coverage: Coverage,
}

/// Validated, inactive collision geometry for one pending generation.
pub struct PreparedDistrict {
    world_id: Id,
    frame: Frame,
    geometry: Geometry,
}

impl PreparedDistrict {
    pub fn revision(&self) -> u32 {
        self.geometry.coverage.revision
    }
}

fn chunk(origin: i64, local: f64) -> i64 {
    // Frame conversion already bounds local coordinates and global origin.
    (origin + (local * 100.).floor() as i64).div_euclid(10_000)
}

fn rect(frame: Frame, a: V, b: V, margin: f64) -> ([i64; 2], [i64; 2]) {
    (
        [
            chunk(frame.origin[0], a.0.min(b.0) - margin),
            chunk(frame.origin[2], a.2.min(b.2) - margin),
        ],
        [
            chunk(frame.origin[0], a.0.max(b.0) + margin),
            chunk(frame.origin[2], a.2.max(b.2) + margin),
        ],
    )
}

impl Coverage {
    fn covers(&self, frame: Frame, a: V, b: V, margin: f64) -> bool {
        if !a.valid() || !b.valid() {
            return false;
        }
        let (lo, hi) = rect(frame, a, b, margin);
        let count = (hi[0] - lo[0] + 1).saturating_mul(hi[1] - lo[1] + 1);
        count <= MAX_TILES as i64
            && (lo[0]..=hi[0]).all(|x| (lo[1]..=hi[1]).all(|z| self.chunks.contains_key(&[x, z])))
    }

    fn near_plans(&self, p: V) -> BTreeSet<Id> {
        self.plans
            .iter()
            .filter(|(_, (lo, hi))| {
                p.0 + HALO >= lo.0 && p.0 - HALO <= hi.0 && p.2 + HALO >= lo.2 && p.2 - HALO <= hi.2
            })
            .map(|(id, _)| *id)
            .collect()
    }

    fn tile_hashes(&self) -> Vec<Id> {
        self.chunks.values().copied().collect()
    }
}

impl DistrictInput {
    fn geometry(mut self, terrain_world: Id) -> Result<Geometry, Error> {
        if self.world == ZERO || self.world != self.render_world || terrain_world == ZERO {
            return Err(Error::SourceMismatch);
        }
        if self.revision == 0
            || !(1..=1_000_000).contains(&self.final_epoch)
            || self.tiles.is_empty()
            || self.tiles.len() > MAX_TILES
            || self.plans.len() > MAX_PLANS
        {
            return Err(Error::ResourceLimit);
        }
        // Validate the frame even for a nature-only window.
        self.frame.local(self.frame.origin, [0; 3])?;
        let mut coverage = Coverage {
            revision: self.revision,
            epoch: self.final_epoch,
            spawn: self.spawn,
            terrain_world,
            chunks: BTreeMap::new(),
            plans: BTreeMap::new(),
        };
        let mut tiles = BTreeMap::new();
        for entry in &self.tiles {
            let t = &entry.tile;
            if entry.world != terrain_world
                || (terrain_world != self.world && t.layer != 0)
                || t.epoch != self.final_epoch
                || t.layer > 1
                || t.source_hash == ZERO
                || t.source_hash != entry.render_hash
                || tiles.insert(t.chunk, entry).is_some()
            {
                return Err(Error::SourceMismatch);
            }
            coverage.chunks.insert(t.chunk, t.source_hash);
        }
        for (&[x, z], entry) in &tiles {
            let tile = &entry.tile;
            if let Some(east) = x.checked_add(1).and_then(|x| tiles.get(&[x, z])) {
                for row in 0..11 {
                    if tile.heights[row * 11 + 10] != east.tile.heights[row * 11] {
                        return Err(Error::SourceMismatch);
                    }
                }
            }
            if let Some(south) = z.checked_add(1).and_then(|z| tiles.get(&[x, z])) {
                if tile.heights[110..] != south.tile.heights[..11] {
                    return Err(Error::SourceMismatch);
                }
            }
        }

        // Stable ordering across producer delivery permutations and reloads.
        self.plans.sort_by_key(|p| p.source_hash);
        let mut solids = Vec::new();
        let mut ladders = Vec::new();
        let mut zones = Vec::new();
        let mut component_ids = BTreeSet::new();
        let mut collider_ids = BTreeSet::new();
        let mut portal_ids = BTreeSet::new();
        for plan in self.plans {
            if solids.len() + plan.colliders.len() > 65_536
                || zones.len() + plan.portals.len() > 8192
            {
                return Err(Error::ResourceLimit);
            }
            if plan.components.iter().any(|c| !component_ids.insert(c.id))
                || plan.colliders.iter().any(|c| !collider_ids.insert(c.id))
                || plan.portals.iter().any(|p| !portal_ids.insert(p.id))
            {
                return Err(Error::InvalidId);
            }
            let (mut geometry, mut plan_zones) = plan.geometry(self.frame, self.world)?;
            let mut lo = V(f64::INFINITY, f64::INFINITY, f64::INFINITY);
            let mut hi = V(f64::NEG_INFINITY, f64::NEG_INFINITY, f64::NEG_INFINITY);
            for (a, b) in geometry
                .solids
                .iter()
                .map(|s| (s.lo, s.hi))
                .chain(plan_zones.iter().map(|z| (z.lo, z.hi)))
            {
                lo = V(lo.0.min(a.0), lo.1.min(a.1), lo.2.min(a.2));
                hi = V(hi.0.max(b.0), hi.1.max(b.1), hi.2.max(b.2));
            }
            // Whole plans only; upstream verifies complete plan closure.
            if !coverage.covers(self.frame, lo, hi, 0.) {
                return Err(Error::Bounds);
            }
            if coverage.plans.insert(plan.source_hash, (lo, hi)).is_some() {
                return Err(Error::InvalidId);
            }
            solids.append(&mut geometry.solids);
            ladders.append(&mut geometry.ladders);
            zones.append(&mut plan_zones);
        }
        for entry in tiles.values() {
            c1::append_terrain(self.frame, &entry.tile, entry.render_hash, &mut solids)?;
        }
        Ok(Geometry {
            world: World::new(solids, ladders),
            zones,
            coverage,
        })
    }

    pub fn build(self) -> Result<Scene, Error> {
        let terrain_world = self.world;
        self.build_with_source(terrain_world)
    }

    /// Local development projection only, after A01 has verified raw records.
    /// Original natural TerrainTile identity is retained, not relabeled.
    pub fn build_development(self, terrain_world: Id) -> Result<Scene, Error> {
        if terrain_world == self.world {
            return Err(Error::SourceMismatch);
        }
        self.build_with_source(terrain_world)
    }

    fn build_with_source(self, terrain_world: Id) -> Result<Scene, Error> {
        let world_id = self.world;
        let frame = self.frame;
        let anchor = frame.local(self.spawn, [0; 3])?;
        let Geometry {
            world,
            zones,
            coverage,
        } = self.geometry(terrain_world)?;
        let player = Controller::spawn_near(&world, anchor).ok_or(Error::Bounds)?;
        if !coverage.covers(frame, anchor, player.position(), HALO)
            || (player.position() - anchor).len() > 0.5
        {
            return Err(Error::Bounds);
        }
        let previous = player.position();
        Ok(Scene {
            world_id,
            // A district has a set of type4 hashes, not a synthetic plan hash.
            plan_hash: ZERO,
            tile_hashes: coverage.tile_hashes(),
            frame,
            world,
            player,
            observer: Observer {
                zones,
                active: BTreeSet::new(),
                events: VecDeque::new(),
                dropped: 0,
                previous,
                recoveries: 0,
                velocity: Some([0; 3]),
                interact_held: false,
            },
            yaw: 0,
            pitch: 0,
            district_latest_revision: coverage.revision,
            district: Some(coverage),
            stream_blocked: false,
        })
    }
}

impl Scene {
    pub fn district_revision(&self) -> Option<u32> {
        self.district.as_ref().map(|d| d.revision)
    }

    pub fn stream_blocked(&self) -> bool {
        self.stream_blocked
    }

    /// Build and validate inactive geometry without moving the player.
    /// A successfully staged revision cannot be replayed after abort.
    pub fn prepare_district(&mut self, input: DistrictInput) -> Result<PreparedDistrict, Error> {
        let terrain_world = input.world;
        self.prepare_with_source(input, terrain_world)
    }

    pub fn prepare_development(
        &mut self,
        input: DistrictInput,
        terrain_world: Id,
    ) -> Result<PreparedDistrict, Error> {
        if terrain_world == input.world {
            return Err(Error::SourceMismatch);
        }
        self.prepare_with_source(input, terrain_world)
    }

    fn prepare_with_source(
        &mut self,
        input: DistrictInput,
        terrain_world: Id,
    ) -> Result<PreparedDistrict, Error> {
        if input.revision <= self.district_latest_revision {
            return Err(Error::SourceMismatch);
        }
        let world_id = input.world;
        let frame = input.frame;
        let prepared = PreparedDistrict {
            world_id,
            frame,
            geometry: input.geometry(terrain_world)?,
        };
        self.validate_prepared(&prepared)?;
        self.district_latest_revision = prepared.revision();
        Ok(prepared)
    }

    fn validate_prepared(&self, prepared: &PreparedDistrict) -> Result<(), Error> {
        let old = self.district.as_ref().ok_or(Error::SourceMismatch)?;
        let coverage = &prepared.geometry.coverage;
        let world = &prepared.geometry.world;
        if prepared.world_id != self.world_id
            || prepared.frame.origin != self.frame.origin
            || prepared.frame.horizontal_limit != self.frame.horizontal_limit
            || prepared.frame.vertical_limit != self.frame.vertical_limit
            || coverage.terrain_world != old.terrain_world
            || coverage.epoch != old.epoch
            || coverage.spawn != old.spawn
            || coverage.revision <= old.revision
        {
            return Err(Error::SourceMismatch);
        }
        let p = self.player.position();
        // An overlapping tile is immutable within this world/epoch.
        if old
            .chunks
            .iter()
            .any(|(k, hash)| coverage.chunks.get(k).is_some_and(|new| new != hash))
            || old.near_plans(p) != coverage.near_plans(p)
        {
            return Err(Error::SourceMismatch);
        }
        if !coverage.covers(self.frame, p, p, HALO)
            || !world.free(p, self.player.height)
            || (self.player.grounded()
                && self.player.contact_material(world) != self.player.contact_material(&self.world))
        {
            return Err(Error::Bounds);
        }
        Ok(())
    }

    /// Check at the shared renderer/physics commit boundary, without mutation.
    pub fn validate_district(&self, prepared: &PreparedDistrict) -> Result<(), Error> {
        if prepared.revision() != self.district_latest_revision {
            return Err(Error::SourceMismatch);
        }
        self.validate_prepared(prepared)
    }

    /// Commit only at a simulation boundary, revalidating the current body.
    /// The caller can discard a prepared value to abort. No pose writes.
    pub fn commit_district(&mut self, prepared: PreparedDistrict) -> Result<(), Error> {
        self.validate_district(&prepared)?;
        let Geometry {
            world,
            zones,
            coverage,
        } = prepared.geometry;
        self.tile_hashes = coverage.tile_hashes();
        self.world = world;
        self.observer.zones = zones;
        self.district = Some(coverage);
        self.stream_blocked = false;
        Ok(())
    }

    pub fn replace_district(&mut self, input: DistrictInput) -> Result<(), Error> {
        let prepared = self.prepare_district(input)?;
        self.commit_district(prepared)
    }

    pub(super) fn advance_district(
        &mut self,
        ns: u64,
        input: Input,
        focused: bool,
        interact: bool,
    ) -> bool {
        if !focused {
            self.player.clock = 0;
            self.player.jump_held = false;
            return true;
        }
        let coverage = self.district.as_ref().expect("district");
        self.player.clock += ns.min(250_000_000) * 60;
        while self.player.clock >= 1_000_000_000 {
            // Speculate only one tick on a clone of the same controller.
            // No accepted movement or observer event crosses missing coverage.
            let mut next = self.player.clone();
            next.clock -= 1_000_000_000;
            if !next.tick(&self.world, input) {
                self.player.clock = 0;
                return false;
            }
            if !coverage.covers(self.frame, self.player.position(), next.position(), HALO) {
                self.player.clock = 0;
                self.stream_blocked = true;
                return true;
            }
            self.player = next;
            self.stream_blocked = false;
            self.observer.observe(&self.player, self.frame, interact);
        }
        true
    }

    pub(super) fn recover_district(&mut self) -> bool {
        let mut next = self.player.clone();
        let coverage = self.district.as_ref().expect("district");
        if !next.recover(&self.world)
            || !coverage.covers(self.frame, self.player.position(), next.position(), HALO)
        {
            return false;
        }
        self.player = next;
        self.observer.observe(&self.player, self.frame, false);
        true
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn tile(x: i64, hash: u8, layer: u8) -> TileInput {
        TileInput {
            world: [1; 32],
            render_hash: [hash; 32],
            tile: TerrainTile {
                chunk: [x, 0],
                origin: [x * 10_000, 0, 0],
                source_hash: [hash; 32],
                step_cm: 1000,
                heights: [0; 121],
                material: 3,
                layer,
                epoch: 6,
            },
        }
    }

    fn plan(x: i64, id: u8) -> PlanInput {
        let origin = [x, 0, 0];
        let min = [0, 0, 4000];
        let max = [1, 300, 4500];
        PlanInput {
            world: [1; 32],
            source_hash: [id; 32],
            render_hash: [id; 32],
            origin,
            components: vec![Component {
                id: [id + 1; 32],
                material: 1,
                min,
                max,
            }],
            colliders: vec![Collider {
                id: [id + 2; 32],
                component: [id + 1; 32],
                source_hash: [id; 32],
                origin,
                shape: 0,
                min,
                max,
                vertices: vec![],
            }],
            portals: vec![],
        }
    }

    fn window(revision: u32, extend: bool) -> DistrictInput {
        let mut plans = vec![plan(5000, 10)];
        let mut tiles = vec![tile(0, 2, 1)];
        if extend {
            plans.push(plan(10_300, 20));
            tiles.push(tile(1, 3, 0));
        }
        DistrictInput {
            world: [1; 32],
            render_world: [1; 32],
            frame: Frame {
                origin: [0; 3],
                horizontal_limit: 1_000_000,
                vertical_limit: 10_000,
            },
            spawn: [9800, 0, 4200],
            final_epoch: 6,
            revision,
            plans,
            tiles,
        }
    }

    #[test]
    fn multi_plan_streaming_preserves_pose_and_blocks_unloaded_seam() {
        let mut s = window(1, false).build().unwrap();
        let forward = Input {
            x: 1.,
            sprint: true,
            ..Input::default()
        };
        for _ in 0..100 {
            assert!(s.advance(16_666_667, forward, true, [0, 0], false));
        }
        assert!(s.stream_blocked());
        assert!(s.player().position().0 <= 99.);
        assert_eq!(s.player().recovery_count(), 0);
        let before = s.pose().unwrap();
        let eye = s.player().eye();
        s.replace_district(window(2, true)).unwrap();
        assert_eq!(s.pose(), Some(before));
        assert_eq!(s.player().eye(), eye);
        assert_eq!(s.district_revision(), Some(2));
        for _ in 0..100 {
            assert!(s.advance(16_666_667, forward, true, [0, 0], false));
        }
        assert!(!s.stream_blocked());
        assert!(s.player().position().0 > 100.);
        assert!(s.player().position().0 <= 102.7);
        assert_eq!(s.player().recovery_count(), 0);
        assert!(s.player().grounded());
        let tick = s.player().ticks();
        let pos = s.player().position();
        assert!(s.replace_district(window(3, false)).is_err());
        assert_eq!(s.player().ticks(), tick);
        assert_eq!(s.player().position(), pos);
        assert_eq!(s.district_revision(), Some(2));
        // Retire the now-distant first building and tile only after moving
        // clear of the seam. The current wall remains.
        let mut next = window(3, true);
        next.tiles.remove(0);
        next.plans.remove(0);
        s.replace_district(next).unwrap();
        assert_eq!(s.player().position(), pos);
        assert_eq!(s.player().ticks(), tick);
        assert_eq!(s.district_revision(), Some(3));
    }

    #[test]
    fn district_rejects_stale_conflicting_or_incomplete_sources() {
        let mut s = window(1, true).build().unwrap();
        let before = s.pose();
        assert!(s.replace_district(window(1, true)).is_err());
        let mut bad = window(2, true);
        bad.tiles[0].tile.source_hash = [99; 32];
        bad.tiles[0].render_hash = [99; 32];
        assert!(s.replace_district(bad).is_err());
        let mut bad = window(2, true);
        bad.tiles[1].tile.heights[0] = 1;
        assert!(s.replace_district(bad).is_err());
        let mut bad = window(2, true);
        bad.plans[1].colliders[0].id = bad.plans[0].colliders[0].id;
        assert!(s.replace_district(bad).is_err());
        let mut bad = window(2, true);
        bad.plans[1].render_hash = [90; 32];
        assert!(s.replace_district(bad).is_err());
        let mut bad = window(2, true);
        bad.tiles.pop();
        assert!(s.replace_district(bad).is_err());
        let mut bad = window(2, true);
        bad.frame.origin[0] += 1;
        assert!(s.replace_district(bad).is_err());
        assert_eq!(s.district_revision(), Some(1));
        assert_eq!(s.pose(), before);
    }

    #[test]
    fn staged_window_revalidates_current_player_before_commit() {
        let mut s = window(1, true).build().unwrap();
        let initial = s.pose();
        let staged = s.prepare_district(window(2, false)).unwrap();
        assert_eq!(s.pose(), initial);
        assert_eq!(s.district_revision(), Some(1));
        let forward = Input {
            x: 1.,
            sprint: true,
            ..Input::default()
        };
        for _ in 0..100 {
            assert!(s.advance(16_666_667, forward, true, [0, 0], false));
        }
        assert!(s.player().position().0 > 100.);
        let before = s.pose();
        assert!(s.commit_district(staged).is_err());
        assert_eq!(s.pose(), before);
        assert_eq!(s.district_revision(), Some(1));
        assert!(s.prepare_district(window(2, true)).is_err());
        let next = s.prepare_district(window(3, true)).unwrap();
        s.commit_district(next).unwrap();
        assert_eq!(s.pose(), before);
        assert_eq!(s.district_revision(), Some(3));
    }

    #[test]
    fn district_delivery_order_and_nature_only_window() {
        let mut a = window(1, true).build().unwrap();
        let mut reversed = window(1, true);
        reversed.plans.reverse();
        reversed.tiles.reverse();
        let mut b = reversed.build().unwrap();
        let forward = Input {
            x: 1.,
            ..Input::default()
        };
        for _ in 0..100 {
            assert!(a.advance(16_666_667, forward, true, [0, 0], false));
            assert!(b.advance(16_666_667, forward, true, [0, 0], false));
        }
        assert_eq!(a.pose(), b.pose());
        assert_eq!(a.player().position(), b.player().position());
        let mut nature = window(1, false);
        nature.plans.clear();
        nature.tiles[0].tile.layer = 0;
        assert!(nature.build().is_ok());
    }
}
