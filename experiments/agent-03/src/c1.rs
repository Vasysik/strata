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

    pub fn tile(
        &self,
        world: [u8; 32],
        chunk: (i64, i64),
        epoch: u32,
        layer: u8,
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
                heights.push(self.query(world, px, pz, epoch, layer)?.surface_y);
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
