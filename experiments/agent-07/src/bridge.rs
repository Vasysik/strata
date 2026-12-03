//! Bounded local JS -> WASM transfer format. Not C1 canonical record bytes.
use crate::{
    c1::{Cm, Collider, Error, Frame, Id, Portal, TerrainTile},
    scene::{Component, DistrictInput, PlanInput, SceneInput, TileInput},
};

pub const MAX_BYTES: usize = 32 * 1024 * 1024;

struct Reader<'a>(&'a [u8]);

impl Reader<'_> {
    fn bytes<const N: usize>(&mut self) -> Result<[u8; N], Error> {
        let bytes = self.0.get(..N).ok_or(Error::Bounds)?;
        self.0 = &self.0[N..];
        bytes.try_into().map_err(|_| Error::Bounds)
    }

    fn u8(&mut self) -> Result<u8, Error> {
        Ok(self.bytes::<1>()?[0])
    }

    fn u16(&mut self) -> Result<u16, Error> {
        Ok(u16::from_le_bytes(self.bytes()?))
    }

    fn u32(&mut self) -> Result<u32, Error> {
        Ok(u32::from_le_bytes(self.bytes()?))
    }

    fn i64(&mut self) -> Result<i64, Error> {
        Ok(i64::from_le_bytes(self.bytes()?))
    }

    fn id(&mut self) -> Result<Id, Error> {
        self.bytes()
    }

    fn point(&mut self) -> Result<Cm, Error> {
        Ok([self.i64()?, self.i64()?, self.i64()?])
    }

    fn count(&mut self, max: usize, minimum_bytes: usize) -> Result<usize, Error> {
        let n = self.u32()? as usize;
        if n > max || n > self.0.len() / minimum_bytes {
            return Err(Error::ResourceLimit);
        }
        Ok(n)
    }

    fn boolean(&mut self) -> Result<bool, Error> {
        match self.u8()? {
            0 => Ok(false),
            1 => Ok(true),
            _ => Err(Error::UnknownKind),
        }
    }
}

fn read_plan(r: &mut Reader<'_>) -> Result<PlanInput, Error> {
    let plan_world = r.id()?;
    let plan_hash = r.id()?;
    let render_plan_hash = r.id()?;
    let plan_origin = r.point()?;
    let mut components = Vec::new();
    for _ in 0..r.count(65_536, 82)? {
        components.push(Component {
            id: r.id()?,
            material: r.u16()?,
            min: r.point()?,
            max: r.point()?,
        });
    }
    let mut colliders = Vec::new();
    for _ in 0..r.count(65_536, 169)? {
        let id = r.id()?;
        let component = r.id()?;
        let source_hash = r.id()?;
        let origin = r.point()?;
        let shape = r.u8()?;
        if shape != 0 {
            return Err(Error::UnsupportedShape);
        }
        colliders.push(Collider {
            id,
            component,
            source_hash,
            origin,
            shape,
            min: r.point()?,
            max: r.point()?,
            vertices: vec![],
        });
    }
    let mut portals = Vec::new();
    for _ in 0..r.count(8192, 150)? {
        let id = r.id()?;
        let from = r.id()?;
        let to = r.id()?;
        let min = r.point()?;
        let max = r.point()?;
        let kind = r.u8()?;
        let blocked = r.boolean()?;
        let mut waypoints = Vec::new();
        for _ in 0..r.count(128, 24)? {
            waypoints.push(r.point()?);
        }
        portals.push(Portal {
            id,
            from,
            to,
            min,
            max,
            kind,
            blocked,
            waypoints,
        });
    }
    Ok(PlanInput {
        world: plan_world,
        source_hash: plan_hash,
        render_hash: render_plan_hash,
        origin: plan_origin,
        components,
        colliders,
        portals,
    })
}

fn read_tiles(r: &mut Reader<'_>) -> Result<Vec<TileInput>, Error> {
    let mut tiles = Vec::new();
    for _ in 0..r.count(64, 1115)? {
        let world = r.id()?;
        let render_hash = r.id()?;
        let source_hash = r.id()?;
        let chunk = [r.i64()?, r.i64()?];
        let origin = r.point()?;
        let epoch = r.u32()?;
        let layer = r.u8()?;
        let step_cm = r.u32()?;
        let material = r.u16()?;
        let mut heights = [0; 121];
        for height in &mut heights {
            *height = r.i64()?;
        }
        tiles.push(TileInput {
            world,
            render_hash,
            tile: TerrainTile {
                chunk,
                origin,
                source_hash,
                step_cm,
                heights,
                material,
                layer,
                epoch,
            },
        });
    }
    Ok(tiles)
}

pub fn decode(bytes: &[u8]) -> Result<SceneInput, Error> {
    if bytes.len() > MAX_BYTES {
        return Err(Error::ResourceLimit);
    }
    let mut r = Reader(bytes);
    if r.bytes::<4>()? != *b"AS07" || r.u16()? != 1 {
        return Err(Error::UnknownKind);
    }
    let world = r.id()?;
    let render_world = r.id()?;
    let frame = Frame {
        origin: r.point()?,
        horizontal_limit: r.i64()?,
        vertical_limit: r.i64()?,
    };
    let spawn = r.point()?;
    let final_epoch = r.u32()?;
    let plan = read_plan(&mut r)?;
    let tiles = read_tiles(&mut r)?;
    if !r.0.is_empty() {
        return Err(Error::Bounds);
    }
    Ok(SceneInput {
        world,
        render_world,
        frame,
        spawn,
        final_epoch,
        plan_world: plan.world,
        plan_hash: plan.source_hash,
        render_plan_hash: plan.render_hash,
        plan_origin: plan.origin,
        components: plan.components,
        colliders: plan.colliders,
        portals: plan.portals,
        tiles,
    })
}

/// AS07 version 2 is a local multi-plan window, not a canonical record.
pub fn decode_district(bytes: &[u8]) -> Result<DistrictInput, Error> {
    if bytes.len() > MAX_BYTES {
        return Err(Error::ResourceLimit);
    }
    let mut r = Reader(bytes);
    if r.bytes::<4>()? != *b"AS07" || r.u16()? != 2 {
        return Err(Error::UnknownKind);
    }
    let world = r.id()?;
    let render_world = r.id()?;
    let frame = Frame {
        origin: r.point()?,
        horizontal_limit: r.i64()?,
        vertical_limit: r.i64()?,
    };
    let spawn = r.point()?;
    let final_epoch = r.u32()?;
    let revision = r.u32()?;
    let mut plans = Vec::new();
    let mut components = 0;
    let mut portals = 0;
    for _ in 0..r.count(64, 132)? {
        let plan = read_plan(&mut r)?;
        components += plan.components.len();
        portals += plan.portals.len();
        if components > 65_536 || portals > 8192 {
            return Err(Error::ResourceLimit);
        }
        plans.push(plan);
    }
    let tiles = read_tiles(&mut r)?;
    if !r.0.is_empty() {
        return Err(Error::Bounds);
    }
    Ok(DistrictInput {
        world,
        render_world,
        frame,
        spawn,
        final_epoch,
        revision,
        plans,
        tiles,
    })
}

/// Distinct local transport for verified development projections. The embedded
/// v2 DTO retains the original source WorldId on each natural tile.
pub fn decode_development(bytes: &[u8]) -> Result<(Id, DistrictInput), Error> {
    if bytes.len() > MAX_BYTES {
        return Err(Error::ResourceLimit);
    }
    let mut r = Reader(bytes);
    if r.bytes::<4>()? != *b"AD07" || r.u16()? != 1 {
        return Err(Error::UnknownKind);
    }
    let source_world = r.id()?;
    let input = decode_district(r.0)?;
    if source_world == [0; 32] || source_world == input.world {
        return Err(Error::SourceMismatch);
    }
    Ok((source_world, input))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rejects_truncated_and_unknown_packets() {
        for n in 0..128 {
            assert!(decode(&vec![0; n]).is_err());
        }
        assert!(decode(b"AS07\x01\x00").is_err());
        assert!(decode(b"AS07\x02\x00").is_err());
        for n in 0..128 {
            assert!(decode_district(&vec![0; n]).is_err());
        }
        assert!(decode_district(b"AS07\x01\x00").is_err());
        assert!(decode_district(b"AS07\x02\x00").is_err());
    }
}
