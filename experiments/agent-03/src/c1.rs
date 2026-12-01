//! C1-shaped experimental terrain producer. A01 owns identity and record hashing.

use super::{generate_samples, lattice, Sample, Water, MACRO_STEPS, MAX_MACRO, SIDE, STEP_CM};

pub const CHUNK_CM: i64 = 10_000;
pub const TILE_STEP_CM: i64 = 1_000;
pub const MACRO_CM: i64 = MACRO_STEPS as i64 * STEP_CM;
pub const BASIN_SIDE: usize = 2 * MACRO_STEPS + 1;
const LIMIT: i64 = 1_000_000_000_000;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum QueryError {
    OutOfBounds,
    WorldMismatch,
    MissingDependency,
    UnknownKind,
    NonCanonical,
    Conflict,
    ResourceLimit,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct WorldContext {
    pub id: [u8; 32],
    pub horizontal_limit: i64,
    pub vertical_limit: i64,
    pub final_epoch: u32,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct TerrainSample {
    pub natural_y: i64,
    pub surface_y: i64,
    pub water_y: Option<i64>,
    pub slope_permille: u32,
    pub biome: u16,
    pub soil: u16,
    pub resource: u16,
    pub moisture: u16,
    pub flood_risk: u16,
    pub suitability: u16,
    pub drainage_to: Option<(i64, i64)>,
    pub discharge: u64,
    pub quality: u8,
}

#[derive(Debug, PartialEq, Eq)]
pub struct TerrainTile {
    pub chunk: (i64, i64),
    pub epoch: u32,
    pub layer: u8,
    pub origin: (i64, i64, i64),
    pub step_cm: u32,
    pub heights: Vec<i64>,
    pub material: u16,
}

impl TerrainTile {
    pub fn indices() -> Vec<u32> {
        let mut out = Vec::with_capacity(600);
        for z in 0..10 {
            for x in 0..10 {
                let a = z * 11 + x;
                let b = a + 1;
                let c = a + 11;
                let d = c + 1;
                out.extend([a, c, b, b, c, d]);
            }
        }
        out
    }
}

pub struct BasinTerrain {
    world: WorldContext,
    origin: (i64, i64),
    samples: Vec<Sample>,
}

impl BasinTerrain {
    /// Fixture only: legacy mixer, explicitly not A01 canonical randomness.
    pub fn fixture(seed: u64, mx: i32, mz: i32) -> Result<Self, QueryError> {
        let mut id = [0; 32];
        id[..8].copy_from_slice(&seed.to_le_bytes());
        let world = WorldContext {
            id,
            horizontal_limit: LIMIT,
            vertical_limit: 10_000_000,
            final_epoch: 100,
        };
        Self::generate_with(world, mx, mz, |x, z, _, stage| lattice(seed, x, z, stage))
    }

    /// Aligned 128 km basin; a single flood crosses its internal macro seams.
    /// Callback returns [-1000,1000] for (coarse_x, coarse_z, scale, slot).
    /// Caller supplies the validated A01 world context and keyed sampler.
    pub fn generate_with(
        world: WorldContext,
        mx: i32,
        mz: i32,
        sample: impl Fn(i64, i64, i64, u64) -> i64,
    ) -> Result<Self, QueryError> {
        if !(1..=LIMIT).contains(&world.horizontal_limit)
            || !(1..=10_000_000).contains(&world.vertical_limit)
            || !(1..=1_000_000).contains(&world.final_epoch)
            || !(-MAX_MACRO..MAX_MACRO).contains(&mx)
            || !(-MAX_MACRO..MAX_MACRO).contains(&mz)
        {
            return Err(QueryError::OutOfBounds);
        }
        let ox = i64::from(mx.div_euclid(2)) * 2 * MACRO_STEPS as i64;
        let oz = i64::from(mz.div_euclid(2)) * 2 * MACRO_STEPS as i64;
        Self::generate_at(world, ox, oz, sample)
    }

    /// The S1 pair (-1,0),(0,0) shares one plan crossing x=0.
    /// This provisional catchment is fixed, never selected by query order.
    pub fn s1_with(
        world: WorldContext,
        sample: impl Fn(i64, i64, i64, u64) -> i64,
    ) -> Result<Self, QueryError> {
        Self::generate_at(world, -(MACRO_STEPS as i64), 0, sample)
    }

    fn generate_at(
        world: WorldContext,
        ox: i64,
        oz: i64,
        sample: impl Fn(i64, i64, i64, u64) -> i64,
    ) -> Result<Self, QueryError> {
        if !(1..=LIMIT).contains(&world.horizontal_limit)
            || !(1..=10_000_000).contains(&world.vertical_limit)
            || !(1..=1_000_000).contains(&world.final_epoch)
        {
            return Err(QueryError::OutOfBounds);
        }
        let side = (BASIN_SIDE - 1) as i64;
        // Full support for the basin; clipped world-edge basin is not S1.
        for coordinate in [ox, oz, ox + side, oz + side] {
            if !(-world.horizontal_limit..world.horizontal_limit).contains(&(coordinate * STEP_CM))
            {
                return Err(QueryError::OutOfBounds);
            }
        }
        let invalid = std::cell::Cell::new(false);
        let checked = |x, z, scale, stage| {
            let value = sample(x, z, scale, stage);
            if !(-1000..=1000).contains(&value) {
                invalid.set(true);
            }
            value.clamp(-1000, 1000)
        };
        let samples = generate_samples(&checked, ox, oz, BASIN_SIDE);
        if invalid.get() {
            return Err(QueryError::OutOfBounds);
        }
        Ok(Self {
            world,
            origin: (ox, oz),
            samples,
        })
    }

    pub fn origin(&self) -> (i64, i64) {
        self.origin
    }

    pub fn world(&self) -> WorldContext {
        self.world
    }

    pub fn samples(&self) -> &[Sample] {
        &self.samples
    }

    fn at(&self, x: i64, z: i64) -> Result<&Sample, QueryError> {
        let dx = x
            .checked_sub(self.origin.0)
            .ok_or(QueryError::OutOfBounds)?;
        let dz = z
            .checked_sub(self.origin.1)
            .ok_or(QueryError::OutOfBounds)?;
        if !(0..BASIN_SIDE as i64).contains(&dx) || !(0..BASIN_SIDE as i64).contains(&dz) {
            return Err(QueryError::OutOfBounds);
        }
        Ok(&self.samples[dz as usize * BASIN_SIDE + dx as usize])
    }

    pub fn macro_samples(&self, mx: i32, mz: i32) -> Result<Vec<Sample>, QueryError> {
        let x = i64::from(mx) * MACRO_STEPS as i64;
        let z = i64::from(mz) * MACRO_STEPS as i64;
        let mut out = Vec::with_capacity(SIDE * SIDE);
        for dz in 0..SIDE as i64 {
            for dx in 0..SIDE as i64 {
                out.push(*self.at(x + dx, z + dz)?);
            }
        }
        Ok(out)
    }

    pub fn query(
        &self,
        world: [u8; 32],
        x: i64,
        z: i64,
        epoch: u32,
        layer: u8,
    ) -> Result<TerrainSample, QueryError> {
        if world != self.world.id {
            return Err(QueryError::WorldMismatch);
        }
        let limit = self.world.horizontal_limit;
        if !(-limit..limit).contains(&x)
            || !(-limit..limit).contains(&z)
            || epoch > self.world.final_epoch
        {
            return Err(QueryError::OutOfBounds);
        }
        match layer {
            0 => {}
            1 => return Err(QueryError::MissingDependency),
            _ => return Err(QueryError::UnknownKind),
        }
        let gx = x.div_euclid(STEP_CM);
        let gz = z.div_euclid(STEP_CM);
        let tx = x.rem_euclid(STEP_CM);
        let tz = z.rem_euclid(STEP_CM);
        let a = self.at(gx, gz)?;
        let nx = gx + if tx == 0 { 0 } else { 1 };
        let nz = gz + if tz == 0 { 0 } else { 1 };
        let b = self.at(nx, gz)?;
        let c = self.at(gx, nz)?;
        let d = self.at(nx, nz)?;
        let mix = |l: i64, r: i64, t: i64| {
            let delta = (i128::from(r) - i128::from(l)) * i128::from(t);
            (i128::from(l) + delta.div_euclid(i128::from(STEP_CM))) as i64
        };
        // One rounding at the end of each linear interpolation.
        let interp = |f: fn(&Sample) -> i64| mix(mix(f(a), f(b), tx), mix(f(c), f(d), tx), tz);
        let natural_y = interp(|s| i64::from(s.natural_cm));
        let vertical = self.world.vertical_limit;
        if !(-vertical..vertical).contains(&natural_y) {
            return Err(QueryError::OutOfBounds);
        }
        let (biome, water_y) = match a.water {
            Water::Ocean if natural_y <= 0 => (2, Some(0)),
            Water::Lake if natural_y < i64::from(a.drainage_cm) => {
                (3, Some(i64::from(a.drainage_cm)))
            }
            Water::River => (3, Some(natural_y)),
            _ => (1, None),
        };
        if water_y.is_some_and(|height| !(-vertical..vertical).contains(&height)) {
            return Err(QueryError::OutOfBounds);
        }
        let soil = if a.rock >= 650 {
            1
        } else if a.moisture >= 650 && a.slope_permille < 100 {
            3
        } else {
            2
        };
        let resource = if biome != 1 {
            3
        } else if a.minerals >= 650 {
            2
        } else if a.rock >= 600 {
            1
        } else {
            0
        };
        Ok(TerrainSample {
            natural_y,
            surface_y: natural_y,
            water_y,
            slope_permille: interp(|s| i64::from(s.slope_permille)) as u32,
            biome,
            soil,
            resource,
            moisture: interp(|s| i64::from(s.moisture)) as u16,
            flood_risk: a.flood_risk,
            suitability: if biome == 1 { a.suitability } else { 0 },
            drainage_to: a.downstream.map(|(x, z)| (x * STEP_CM, z * STEP_CM)),
            discharge: u64::from(a.discharge),
            // Unknown external inflow can affect interior discharge, too.
            quality: 0,
        })
    }

    pub fn query_with_grade(
        &self,
        world: [u8; 32],
        x: i64,
        z: i64,
        epoch: u32,
        layer: u8,
        grade: &GradeOverlay,
    ) -> Result<TerrainSample, QueryError> {
        if grade.world != self.world || world != self.world.id {
            return Err(QueryError::WorldMismatch);
        }
        let mut sample = self.query(world, x, z, epoch, 0)?;
        match layer {
            0 => return Ok(sample),
            1 => {}
            _ => return Err(QueryError::UnknownKind),
        }
        if epoch > grade.through_epoch {
            return Err(QueryError::MissingDependency);
        }
        let delta = grade.delta_at(x, z, epoch);
        sample.surface_y = sample
            .natural_y
            .checked_add(i64::from(delta))
            .ok_or(QueryError::OutOfBounds)?;
        let v = self.world.vertical_limit;
        if !(-v..v).contains(&sample.surface_y) {
            return Err(QueryError::OutOfBounds);
        }
        // Hydrology is a natural-layer proxy, not recomputed after construction.
        // Cut/fill never changes natural_y or claims reconciled water quality.
        Ok(sample)
    }

    /// Evaluate the exact 10 m triangle surface used by type-10 tiles.
    /// No new noise or collision-specific interpolation. Floor in cm;
    /// physical consumers may retain the rational height for sub-cm precision.
    pub fn mesh_surface_y(
        &self,
        world: [u8; 32],
        x: i64,
        z: i64,
        epoch: u32,
        grade: Option<&GradeOverlay>,
    ) -> Result<i64, QueryError> {
        let x0 = x
            .div_euclid(TILE_STEP_CM)
            .checked_mul(TILE_STEP_CM)
            .ok_or(QueryError::OutOfBounds)?;
        let z0 = z
            .div_euclid(TILE_STEP_CM)
            .checked_mul(TILE_STEP_CM)
            .ok_or(QueryError::OutOfBounds)?;
        let x1 = x0
            .checked_add(TILE_STEP_CM)
            .ok_or(QueryError::OutOfBounds)?;
        let z1 = z0
            .checked_add(TILE_STEP_CM)
            .ok_or(QueryError::OutOfBounds)?;
        let height = |px, pz| {
            match grade {
                Some(g) => self.query_with_grade(world, px, pz, epoch, 1, g),
                None => self.query(world, px, pz, epoch, 0),
            }
            .map(|s| i128::from(s.surface_y))
        };
        let tx = i128::from(x.rem_euclid(TILE_STEP_CM));
        let tz = i128::from(z.rem_euclid(TILE_STEP_CM));
        let step = i128::from(TILE_STEP_CM);
        let b = height(x1, z0)?;
        let c = height(x0, z1)?;
        let numerator = if tx + tz <= step {
            height(x0, z0)? * (step - tx - tz) + b * tx + c * tz
        } else {
            b * (step - tz) + c * (step - tx) + height(x1, z1)? * (tx + tz - step)
        };
        i64::try_from(numerator.div_euclid(step)).map_err(|_| QueryError::OutOfBounds)
    }

    pub fn tile_with_grade(
        &self,
        world: [u8; 32],
        chunk: (i64, i64),
        epoch: u32,
        grade: &GradeOverlay,
    ) -> Result<TerrainTile, QueryError> {
        self.tile_from(chunk, epoch, 1, |x, z| {
            self.query_with_grade(world, x, z, epoch, 1, grade)
                .map(|s| s.surface_y)
        })
    }

    pub fn tile(
        &self,
        world: [u8; 32],
        chunk: (i64, i64),
        epoch: u32,
        layer: u8,
    ) -> Result<TerrainTile, QueryError> {
        self.tile_from(chunk, epoch, layer, |x, z| {
            self.query(world, x, z, epoch, layer).map(|s| s.surface_y)
        })
    }

    fn tile_from(
        &self,
        chunk: (i64, i64),
        epoch: u32,
        layer: u8,
        height: impl Fn(i64, i64) -> Result<i64, QueryError>,
    ) -> Result<TerrainTile, QueryError> {
        let x = chunk
            .0
            .checked_mul(CHUNK_CM)
            .ok_or(QueryError::OutOfBounds)?;
        let z = chunk
            .1
            .checked_mul(CHUNK_CM)
            .ok_or(QueryError::OutOfBounds)?;
        let mut heights = Vec::with_capacity(121);
        for dz in 0..11 {
            for dx in 0..11 {
                let px = x
                    .checked_add(dx * TILE_STEP_CM)
                    .ok_or(QueryError::OutOfBounds)?;
                let pz = z
                    .checked_add(dz * TILE_STEP_CM)
                    .ok_or(QueryError::OutOfBounds)?;
                heights.push(height(px, pz)?);
            }
        }
        Ok(TerrainTile {
            chunk,
            epoch,
            layer,
            origin: (x, 0, z),
            step_cm: TILE_STEP_CM as u32,
            heights,
            material: 1,
        })
    }
}

/// Temporary logical adapter for A04's immutable S1 grade instructions.
/// One rectangle per parcel ID per epoch; a later revision supersedes it.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub struct GradePatch {
    pub parcel: [u8; 32],
    pub min_x: i64,
    pub min_z: i64,
    pub max_x: i64,
    pub max_z: i64,
    pub epoch: u32,
    pub delta_cm: i32,
}

#[derive(Debug)]
pub struct GradeOverlay {
    world: WorldContext,
    through_epoch: u32,
    patches: Vec<GradePatch>,
    ends: Vec<u32>,
}

impl GradeOverlay {
    pub fn new(
        world: WorldContext,
        through_epoch: u32,
        patches: Vec<GradePatch>,
    ) -> Result<Self, QueryError> {
        // S1 bounded linear point lookup and pairwise overlap validation.
        if patches.len() > 4096 {
            return Err(QueryError::ResourceLimit);
        }
        if through_epoch > world.final_epoch
            || through_epoch > 1_000_000
            || !(1..=LIMIT).contains(&world.horizontal_limit)
            || !(1..=10_000_000).contains(&world.vertical_limit)
        {
            return Err(QueryError::OutOfBounds);
        }
        let l = world.horizontal_limit;
        if patches.windows(2).any(|w| w[0] >= w[1]) {
            return Err(QueryError::NonCanonical);
        }
        for p in &patches {
            if p.parcel == [0; 32]
                || p.epoch == 0
                || p.epoch > through_epoch
                || p.min_x >= p.max_x
                || p.min_z >= p.max_z
                || p.min_x < -l
                || p.min_z < -l
                || p.max_x > l
                || p.max_z > l
                || i64::from(p.delta_cm).abs() >= world.vertical_limit
            {
                return Err(QueryError::OutOfBounds);
            }
        }
        // Latest record per parcel at the requested epoch; overlap is rejected
        // only while two patches are simultaneously active.
        let mut order: Vec<_> = (0..patches.len()).collect();
        order.sort_unstable_by_key(|&i| (patches[i].parcel, patches[i].epoch));
        let mut ends = vec![through_epoch + 1; patches.len()];
        for pair in order.windows(2) {
            let (a, b) = (pair[0], pair[1]);
            if patches[a].parcel == patches[b].parcel {
                if patches[a].epoch == patches[b].epoch {
                    return Err(QueryError::Conflict);
                }
                ends[a] = patches[b].epoch;
            }
        }
        for (i, p) in patches.iter().enumerate() {
            if patches[..i].iter().enumerate().any(|(j, q)| {
                p.epoch < ends[j]
                    && q.epoch < ends[i]
                    && p.min_x < q.max_x
                    && q.min_x < p.max_x
                    && p.min_z < q.max_z
                    && q.min_z < p.max_z
            }) {
                return Err(QueryError::Conflict);
            }
        }
        Ok(Self {
            world,
            through_epoch,
            patches,
            ends,
        })
    }

    pub fn patches(&self) -> &[GradePatch] {
        &self.patches
    }

    fn delta_at(&self, x: i64, z: i64, epoch: u32) -> i32 {
        self.patches
            .iter()
            .zip(&self.ends)
            .find(|(p, end)| {
                (p.epoch..**end).contains(&epoch)
                    && (p.min_x..p.max_x).contains(&x)
                    && (p.min_z..p.max_z).contains(&z)
            })
            .map_or(0, |(p, _)| p.delta_cm)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn internal_macro_seam_and_flow() {
        let basin = BasinTerrain::fixture(42, -1, 0).unwrap();
        let east = basin.macro_samples(-1, 0).unwrap();
        let west = basin.macro_samples(-2, 0).unwrap();
        for row in 0..SIDE {
            assert_eq!(west[row * SIDE + SIDE - 1], east[row * SIDE]);
        }
        let a = basin.samples();
        let mut input = 0u64;
        let mut output = 0u64;
        let mut crossing = 0;
        for v in a {
            input += u64::from(v.rainfall);
            if let Some((x, z)) = v.downstream {
                let next = basin.at(x, z).unwrap();
                assert!(next.discharge > v.discharge);
                assert!(next.drainage_cm <= v.drainage_cm);
                if v.x.div_euclid(MACRO_STEPS as i64) != x.div_euclid(MACRO_STEPS as i64)
                    && z > basin.origin.1
                    && z < basin.origin.1 + (BASIN_SIDE - 1) as i64
                {
                    crossing += 1;
                }
            } else {
                output += u64::from(v.discharge);
            }
        }
        assert_eq!(input, output);
        assert!(crossing > 0);
        let repeat = BasinTerrain::fixture(42, -2, 0).unwrap();
        assert_eq!(basin.samples(), repeat.samples());
    }

    #[test]
    fn cross_zero_grade_and_order() {
        let world = WorldContext {
            id: [7; 32],
            horizontal_limit: LIMIT,
            vertical_limit: 10_000_000,
            final_epoch: 6,
        };
        let build = || BasinTerrain::s1_with(world, |x, z, _, s| lattice(42, x, z, s)).unwrap();
        let a = build();
        let patch = GradePatch {
            parcel: [1; 32],
            min_x: -2_000,
            min_z: 0,
            max_x: 2_000,
            max_z: 10_000,
            epoch: 2,
            delta_cm: -300,
        };
        let grade = GradeOverlay::new(world, 6, vec![patch]).unwrap();
        let west = a.tile_with_grade(world.id, (-1, 0), 6, &grade).unwrap();
        let east = a.tile_with_grade(world.id, (0, 0), 6, &grade).unwrap();
        let b = build();
        assert_eq!(
            b.tile_with_grade(world.id, (0, 0), 6, &grade).unwrap(),
            east
        );
        assert_eq!(
            b.tile_with_grade(world.id, (-1, 0), 6, &grade).unwrap(),
            west
        );
        for z in 0..11 {
            assert_eq!(west.heights[z * 11 + 10], east.heights[z * 11]);
        }
        for x in [-2_001, -2_000, -1, 0, 1_999, 2_000] {
            let natural = a.query(world.id, x, 0, 6, 0).unwrap();
            let graded = a.query_with_grade(world.id, x, 0, 6, 1, &grade).unwrap();
            assert_eq!(graded.natural_y, natural.natural_y);
            let delta = if (-2_000..2_000).contains(&x) {
                -300
            } else {
                0
            };
            assert_eq!(graded.surface_y, natural.natural_y + delta);
            let early = a.query_with_grade(world.id, x, 0, 1, 1, &grade).unwrap();
            assert_eq!(early.surface_y, natural.natural_y);
        }
        // A later same-parcel revision supersedes, rather than adds to, the old delta.
        let mut revised = patch;
        revised.epoch = 4;
        revised.delta_cm = 120;
        let revisions = GradeOverlay::new(world, 6, vec![patch, revised]).unwrap();
        assert_eq!(revisions.delta_at(0, 0, 3), -300);
        assert_eq!(revisions.delta_at(0, 0, 4), 120);
        assert_eq!(
            a.mesh_surface_y(world.id, 0, 1_000, 6, Some(&grade))
                .unwrap(),
            east.heights[11]
        );
        let mut overlapping = patch;
        overlapping.parcel = [2; 32];
        assert!(matches!(
            GradeOverlay::new(world, 6, vec![patch, overlapping]),
            Err(QueryError::Conflict)
        ));
        assert!(matches!(
            GradeOverlay::new(world, 6, vec![overlapping, patch]),
            Err(QueryError::NonCanonical)
        ));
    }

    #[test]
    fn c1_query_and_tile() {
        let b = BasinTerrain::fixture(42, -1, 0).unwrap();
        let id = b.world().id;
        let left = b.tile(id, (-641, 10), 0, 0).unwrap();
        let right = b.tile(id, (-640, 10), 0, 0).unwrap();
        assert_eq!(left.heights.len(), 121);
        for row in 0..11 {
            assert_eq!(left.heights[row * 11 + 10], right.heights[row * 11]);
        }
        let indices = TerrainTile::indices();
        assert_eq!(indices.len(), 600);
        assert_eq!(&indices[..6], &[0, 11, 1, 1, 11, 12]);
        assert!(indices.iter().all(|i| *i < 121));
        let s = b.query(id, -MACRO_CM, 100_000, 0, 0).unwrap();
        assert_eq!(s.natural_y, s.surface_y);
        assert_eq!(s.quality, 0);
        assert_eq!(
            b.query(id, -MACRO_CM, 0, 0, 1),
            Err(QueryError::MissingDependency)
        );
        assert_eq!(
            b.query([9; 32], -MACRO_CM, 0, 0, 0),
            Err(QueryError::WorldMismatch)
        );
        assert_eq!(b.query(id, i64::MAX, 0, 0, 0), Err(QueryError::OutOfBounds));
    }
}
