//! Checked integer coordinates and unbiased bounded sampling, C1.
#![forbid(unsafe_code)]
use strata_core::{Error, Manifest, CHUNK_CM, LIMIT, MACRO_CM, REGION_CM};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Coord(i64);
impl Coord {
    pub fn new(cm: i64) -> Result<Self, Error> {
        Self::wide(i128::from(cm))
    }
    fn wide(cm: i128) -> Result<Self, Error> {
        if !(-i128::from(LIMIT)..i128::from(LIMIT)).contains(&cm) {
            return Err(Error::Coordinate);
        }
        Ok(Self(cm as i64))
    }
    pub fn cm(self) -> i64 {
        self.0
    }
    pub fn from_meters(m: i64) -> Result<Self, Error> {
        Self::wide(i128::from(m) * 100)
    }
    pub fn checked_add(self, delta_cm: i64) -> Result<Self, Error> {
        Self::wide(i128::from(self.0) + i128::from(delta_cm))
    }
    pub fn checked_sub(self, other: Self) -> Result<Self, Error> {
        Self::wide(i128::from(self.0) - i128::from(other.0))
    }
    /// Authoritative scaling uses floor, never nearest rounding.
    pub fn scale_floor(self, numerator: i64, denominator: i64) -> Result<Self, Error> {
        if denominator <= 0 {
            return Err(Error::Divisor);
        }
        Self::wide(
            (i128::from(self.0) * i128::from(numerator)).div_euclid(i128::from(denominator)),
        )
    }
    pub fn split(self, grid: Grid) -> (i64, i64) {
        let size = grid.size();
        (self.0.div_euclid(size), self.0.rem_euclid(size))
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Vec3 {
    pub x: i64,
    pub y: i64,
    pub z: i64,
}
impl Vec3 {
    pub fn validate(self, manifest: &Manifest) -> Result<(), Error> {
        if !(-manifest.genesis().l..manifest.genesis().l).contains(&self.x)
            || !(-manifest.genesis().l..manifest.genesis().l).contains(&self.z)
            || !(-manifest.genesis().v..manifest.genesis().v).contains(&self.y)
        {
            return Err(Error::Coordinate);
        }
        Ok(())
    }
    pub fn translate(self, delta: Self, manifest: &Manifest) -> Result<Self, Error> {
        self.validate(manifest)?;
        let p = Self {
            x: self.x.checked_add(delta.x).ok_or(Error::Overflow)?,
            y: self.y.checked_add(delta.y).ok_or(Error::Overflow)?,
            z: self.z.checked_add(delta.z).ok_or(Error::Overflow)?,
        };
        p.validate(manifest)?;
        Ok(p)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Grid {
    Region,
    Chunk,
    Macro,
}
impl Grid {
    pub fn size(self) -> i64 {
        match self {
            Self::Region => REGION_CM,
            Self::Chunk => CHUNK_CM,
            Self::Macro => MACRO_CM,
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Aabb {
    pub min: Vec3,
    pub max: Vec3,
}
impl Aabb {
    /// Local or global half-open bounds; caller validates coordinate space.
    pub fn validate(self) -> Result<(), Error> {
        if self.min.x >= self.max.x || self.min.y >= self.max.y || self.min.z >= self.max.z {
            return Err(Error::Coordinate);
        }
        Ok(())
    }
}

/// Returns (value, accepted draw index); no modulo bias.
pub fn bounded_from(
    mut draw: u64,
    bound: u64,
    mut next: impl FnMut(u64) -> u64,
) -> Result<(u64, u64), Error> {
    if bound == 0 {
        return Err(Error::Divisor);
    }
    let n = u128::from(bound);
    let cutoff = ((1u128 << 64) / n) * n;
    loop {
        let value = next(draw);
        if u128::from(value) < cutoff {
            return Ok((value % bound, draw));
        }
        draw = draw.checked_add(1).ok_or(Error::Overflow)?;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn rejection_and_overflow() {
        assert_eq!(
            bounded_from(0, 10, |i| if i == 0 { u64::MAX } else { 17 }),
            Ok((7, 1))
        );
        assert_eq!(
            bounded_from(u64::MAX, 10, |_| u64::MAX),
            Err(Error::Overflow)
        );
        assert_eq!(bounded_from(0, 0, |_| panic!()), Err(Error::Divisor));
        assert_eq!(bounded_from(0, 1, |_| u64::MAX), Ok((0, 0)));
    }
}
