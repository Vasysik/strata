//! S1 consumer. This is a local typed bridge, not a second canonical codec.
use crate::{
    c1::{self, Cm, Collider, Error, Frame, Id, Portal, PoseSample, TerrainTile},
    Controller, Input, World, V,
};
use std::collections::{BTreeMap, BTreeSet, VecDeque};

const ZERO: Id = [0; 32];
const MAX_EVENTS: usize = 512;

mod district;
pub use district::{DistrictInput, PreparedDistrict};

#[derive(Clone, Debug)]
pub struct Component {
    pub id: Id,
    pub material: u16,
    pub min: Cm,
    pub max: Cm,
}

#[derive(Clone, Debug)]
pub struct TileInput {
    pub world: Id,
    pub render_hash: Id,
    pub tile: TerrainTile,
}

/// One complete verified building plan and its exact collision records.
pub struct PlanInput {
    pub world: Id,
    pub source_hash: Id,
    pub render_hash: Id,
    pub origin: Cm,
    pub components: Vec<Component>,
    pub colliders: Vec<Collider>,
    pub portals: Vec<Portal>,
}

impl PlanInput {
    fn geometry(&self, frame: Frame, world_id: Id) -> Result<(World, Vec<Zone>), Error> {
        if self.world != world_id
            || self.source_hash == ZERO
            || self.source_hash != self.render_hash
        {
            return Err(Error::SourceMismatch);
        }
        if self.components.is_empty()
            || self.components.len() > 65_536
            || self.components.len() != self.colliders.len()
        {
            return Err(Error::ResourceLimit);
        }
        if self.components.windows(2).any(|p| p[0].id >= p[1].id) {
            return Err(Error::InvalidId);
        }
        let components: BTreeMap<_, _> = self.components.iter().map(|c| (c.id, c)).collect();
        let mut world = c1::world(
            frame,
            self.origin,
            self.source_hash,
            &self.colliders,
            &self.portals,
            None,
        )?;
        let mut seen = BTreeSet::new();
        for (solid, collider) in world.solids.iter_mut().zip(&self.colliders) {
            let component = components
                .get(&collider.component)
                .ok_or(Error::InvalidId)?;
            if !seen.insert(collider.component)
                || component.min != collider.min
                || component.max != collider.max
                || !(1..=6).contains(&component.material)
            {
                return Err(Error::SourceMismatch);
            }
            solid.material = component.material;
        }
        let zones = self
            .portals
            .iter()
            .map(|p| {
                Ok(Zone {
                    id: p.id,
                    lo: frame.local(self.origin, p.min)?,
                    hi: frame.local(self.origin, p.max)?,
                    blocked: p.blocked,
                })
            })
            .collect::<Result<Vec<_>, Error>>()?;
        Ok((world, zones))
    }
}

pub struct SceneInput {
    pub world: Id,
    pub render_world: Id,
    pub frame: Frame,
    pub spawn: Cm,
    pub final_epoch: u32,
    pub plan_world: Id,
    pub plan_hash: Id,
    pub render_plan_hash: Id,
    pub plan_origin: Cm,
    pub components: Vec<Component>,
    pub colliders: Vec<Collider>,
    pub portals: Vec<Portal>,
    pub tiles: Vec<TileInput>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Event {
    pub kind: u8, // 1 enter, 2 exit, 3 interact request, 4 recovery
    pub portal: Id,
    pub tick: u64,
}

#[derive(Clone, Copy)]
struct Zone {
    id: Id,
    lo: V,
    hi: V,
    blocked: bool,
}

impl Zone {
    fn near(self, player: &Controller) -> bool {
        let p = player.position();
        p.0 >= self.lo.0 - 0.30
            && p.0 <= self.hi.0 + 0.30
            && p.1 + 1.0 >= self.lo.1
            && p.1 <= self.hi.1
            && p.2 >= self.lo.2 - 0.30
            && p.2 <= self.hi.2 + 0.30
    }
}

struct Observer {
    zones: Vec<Zone>,
    active: BTreeSet<Id>,
    events: VecDeque<Event>,
    dropped: u64,
    previous: V,
    recoveries: u64,
    velocity: Option<[i32; 3]>,
    interact_held: bool,
}

impl Observer {
    fn push(&mut self, event: Event) {
        if self.events.len() == MAX_EVENTS {
            self.dropped = self.dropped.saturating_add(1);
        } else {
            self.events.push_back(event);
        }
    }

    fn observe(&mut self, player: &Controller, frame: Frame, interact: bool) {
        let tick = player.ticks();
        if self.recoveries != player.recovery_count() {
            self.recoveries = player.recovery_count();
            self.velocity = None;
            self.push(Event {
                kind: 4,
                portal: ZERO,
                tick,
            });
        } else {
            self.velocity = c1::pose(frame, player, self.previous, 1, 0, 0)
                .ok()
                .map(|p| p.velocity);
        }
        self.previous = player.position();
        let now: BTreeSet<_> = self
            .zones
            .iter()
            .filter(|z| !z.blocked && z.near(player))
            .map(|z| z.id)
            .collect();
        let changes: Vec<_> = self
            .active
            .difference(&now)
            .map(|id| Event {
                kind: 2,
                portal: *id,
                tick,
            })
            .chain(now.difference(&self.active).map(|id| Event {
                kind: 1,
                portal: *id,
                tick,
            }))
            .collect();
        for event in changes {
            self.push(event);
        }
        self.active = now;
        if interact && !self.interact_held {
            if let Some(id) = self.zones.iter().find(|z| z.near(player)).map(|z| z.id) {
                self.push(Event {
                    kind: 3,
                    portal: id,
                    tick,
                });
            }
        }
        self.interact_held = interact;
    }
}

pub struct Scene {
    pub world_id: Id,
    pub plan_hash: Id,
    pub tile_hashes: Vec<Id>,
    frame: Frame,
    world: World,
    player: Controller,
    observer: Observer,
    yaw: i16,
    pitch: i16,
    district: Option<district::Coverage>,
    district_latest_revision: u32,
    stream_blocked: bool,
}

impl SceneInput {
    pub fn build(self) -> Result<Scene, Error> {
        if self.world == ZERO
            || self.world != self.render_world
            || self.world != self.plan_world
            || self.plan_hash == ZERO
            || self.plan_hash != self.render_plan_hash
        {
            return Err(Error::SourceMismatch);
        }
        if self.tiles.is_empty()
            || self.tiles.len() > 64
            || self.components.is_empty()
            || self.components.len() > 65_536
            || self.components.len() != self.colliders.len()
        {
            return Err(Error::ResourceLimit);
        }
        let plan = PlanInput {
            world: self.plan_world,
            source_hash: self.plan_hash,
            render_hash: self.render_plan_hash,
            origin: self.plan_origin,
            components: self.components,
            colliders: self.colliders,
            portals: self.portals,
        };
        let (mut world, zones) = plan.geometry(self.frame, self.world)?;
        let mut tiles = BTreeMap::new();
        let epoch = self.final_epoch;
        for entry in &self.tiles {
            let tile = &entry.tile;
            if entry.world != self.world
                || tile.epoch != epoch
                || !(1..=1_000_000).contains(&epoch)
                || tile.layer != 1
                || tiles.insert(tile.chunk, tile).is_some()
            {
                return Err(Error::SourceMismatch);
            }
            c1::append_terrain(self.frame, tile, entry.render_hash, &mut world.solids)?;
        }
        for (&[x, z], tile) in &tiles {
            if let Some(east) = x.checked_add(1).and_then(|x| tiles.get(&[x, z])) {
                for row in 0..11 {
                    if tile.heights[row * 11 + 10] != east.heights[row * 11] {
                        return Err(Error::SourceMismatch);
                    }
                }
            }
            if let Some(south) = z.checked_add(1).and_then(|z| tiles.get(&[x, z])) {
                if tile.heights[110..] != south.heights[..11] {
                    return Err(Error::SourceMismatch);
                }
            }
        }
        let spawn_chunk = [
            self.spawn[0].div_euclid(10_000),
            self.spawn[2].div_euclid(10_000),
        ];
        if !tiles.contains_key(&spawn_chunk) {
            return Err(Error::Bounds);
        }
        let world = World::new(world.solids, world.ladders);
        let spawn = self.frame.local(self.spawn, [0; 3])?;
        let player = Controller::spawn_near(&world, spawn).ok_or(Error::Bounds)?;
        // Do not accept a fallback spawn on another floor or far from the road.
        if (player.position() - spawn).len() > 0.5 {
            return Err(Error::Bounds);
        }
        let observer = Observer {
            zones,
            active: BTreeSet::new(),
            events: VecDeque::new(),
            dropped: 0,
            previous: player.position(),
            recoveries: 0,
            velocity: Some([0; 3]),
            interact_held: false,
        };
        Ok(Scene {
            world_id: self.world,
            plan_hash: self.plan_hash,
            tile_hashes: self.tiles.iter().map(|t| t.tile.source_hash).collect(),
            frame: self.frame,
            world,
            player,
            observer,
            yaw: 0,
            pitch: 0,
            district: None,
            district_latest_revision: 0,
            stream_blocked: false,
        })
    }
}

impl Scene {
    pub fn advance(
        &mut self,
        ns: u64,
        input: Input,
        focused: bool,
        angles: [i16; 2],
        interact: bool,
    ) -> bool {
        let [yaw, pitch] = angles;
        if !(-18000..18000).contains(&yaw) || !(-9000..=9000).contains(&pitch) {
            return false;
        }
        if !focused {
            self.observer.interact_held = false;
        } else {
            self.yaw = yaw;
            self.pitch = pitch;
        }
        if self.district.is_some() {
            return self.advance_district(ns, input, focused, interact);
        }
        let frame = self.frame;
        let observer = &mut self.observer;
        self.player
            .advance_observed(&self.world, ns, input, focused, |p| {
                observer.observe(p, frame, interact);
            })
    }

    pub fn player(&self) -> &Controller {
        &self.player
    }

    pub fn pose(&self) -> Option<PoseSample> {
        Some(PoseSample {
            tick: self.player.ticks(),
            feet: self.frame.global(self.player.position()).ok()?,
            yaw: self.yaw,
            pitch: self.pitch,
            velocity: self.observer.velocity?,
            stance: if self.player.climbing() {
                2
            } else if self.player.crouched() {
                1
            } else {
                0
            },
        })
    }

    pub fn contact_material(&self) -> u16 {
        self.player.contact_material(&self.world)
    }

    pub fn recover(&mut self) -> bool {
        if self.district.is_some() {
            return self.recover_district();
        }
        if !self.player.recover(&self.world) {
            return false;
        }
        self.observer.observe(&self.player, self.frame, false);
        true
    }

    pub fn next_event(&mut self) -> Option<Event> {
        self.observer.events.pop_front()
    }

    pub fn dropped_events(&self) -> u64 {
        self.observer.dropped
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn input() -> SceneInput {
        let tile = TerrainTile {
            chunk: [0, 0],
            origin: [0; 3],
            source_hash: [9; 32],
            step_cm: 1000,
            heights: [0; 121],
            material: 3,
            layer: 1,
            epoch: 6,
        };
        SceneInput {
            world: [1; 32],
            render_world: [1; 32],
            frame: Frame {
                origin: [0; 3],
                horizontal_limit: 1_000_000,
                vertical_limit: 10_000,
            },
            spawn: [200, 0, 500],
            final_epoch: 6,
            plan_world: [1; 32],
            plan_hash: [2; 32],
            render_plan_hash: [2; 32],
            plan_origin: [0; 3],
            components: vec![Component {
                id: [3; 32],
                material: 1,
                min: [400, 0, 400],
                max: [420, 300, 600],
            }],
            colliders: vec![Collider {
                id: [4; 32],
                component: [3; 32],
                source_hash: [2; 32],
                origin: [0; 3],
                shape: 0,
                min: [400, 0, 400],
                max: [420, 300, 600],
                vertices: vec![],
            }],
            portals: vec![Portal {
                id: [5; 32],
                from: ZERO,
                to: [6; 32],
                min: [250, 0, 450],
                max: [270, 210, 550],
                kind: 1,
                blocked: false,
                waypoints: vec![[260, 0, 500]],
            }],
            tiles: vec![TileInput {
                world: [1; 32],
                render_hash: [9; 32],
                tile,
            }],
        }
    }

    #[test]
    fn scene_material_pose_portal_and_wall() {
        let mut s = input().build().unwrap();
        for _ in 0..120 {
            assert!(s.advance(
                17_000_000,
                Input {
                    x: 1.,
                    sprint: true,
                    ..Input::default()
                },
                true,
                [0, 0],
                true,
            ));
        }
        let p = s.pose().unwrap();
        assert_eq!(p.stance, 0);
        assert!(p.feet[0] <= 370);
        assert!(p.feet[0] >= 360);
        assert_eq!(s.contact_material(), 3);
        assert_eq!(s.player().recovery_count(), 0);
        assert!((s.player().eye().1 - s.player().position().1 - 1.63).abs() < 1e-8);
        let mut kinds = Vec::new();
        while let Some(event) = s.next_event() {
            kinds.push(event.kind);
        }
        assert!(kinds.contains(&1));
        assert!(kinds.contains(&2));
    }

    #[test]
    fn rejects_missing_or_mismatched_geometry() {
        let mut a = input();
        a.tiles.clear();
        assert!(a.build().is_err());
        let mut b = input();
        b.tiles[0].render_hash = [8; 32];
        assert!(b.build().is_err());
        let mut c = input();
        c.render_world = [8; 32];
        assert!(c.build().is_err());
        let mut d = input();
        d.components[0].min[0] += 1;
        assert!(d.build().is_err());
        let mut e = input();
        e.tiles[0].tile.layer = 0;
        assert!(e.build().is_err());
        let mut f = input();
        let mut next = f.tiles[0].clone();
        next.tile.chunk = [1, 0];
        next.tile.origin = [10_000, 0, 0];
        next.tile.heights[0] = 1;
        f.tiles.push(next);
        assert!(f.build().is_err());
    }
}
