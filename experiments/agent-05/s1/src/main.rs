//! S1 assembly: actual A04 records, A01 codec, A02 mesh and A07 physics.
mod slots;

use std::collections::{BTreeMap, BTreeSet, VecDeque};
use std::fmt::Write as _;
use std::fs;
use std::path::{Path, PathBuf};

use strata_a02::c1 as render;
use strata_a05_panel::{generate, validate, Bounds, BuildingPlan, Point, SiteFixture, Solid};
use strata_a07_controller::{c1 as physics, scene as sim, Input};
use strata_core::{commitment, hex, Hash, Manifest};
use strata_math::{Aabb, Vec3};
use strata_world::{records as rec, ChunkKey, ObjectKey, Stage};

type Cm = [i64; 3];
type Chunk = (i64, i64);
type Tiles = BTreeMap<Chunk, rec::TerrainTile>;
const ZERO: Hash = [0; 32];

fn err(e: impl std::fmt::Debug) -> String {
    format!("{e:?}")
}
fn vec3(p: Cm) -> Vec3 {
    Vec3 {
        x: p[0],
        y: p[1],
        z: p[2],
    }
}
fn cm(p: Vec3) -> Cm {
    [p.x, p.y, p.z]
}
fn aabb(min: Cm, max: Cm) -> Aabb {
    Aabb {
        min: vec3(min),
        max: vec3(max),
    }
}
fn parse_hex<const N: usize>(s: &str) -> Result<[u8; N], String> {
    if s.len() != N * 2
        || !s
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err("invalid lowercase hex".into());
    }
    let mut out = [0; N];
    for (i, v) in out.iter_mut().enumerate() {
        *v = u8::from_str_radix(&s[i * 2..i * 2 + 2], 16).map_err(err)?;
    }
    Ok(out)
}
fn local(p: Point, turn: u8) -> Cm {
    let [x, z, y] = p.map(i64::from);
    match turn {
        0 => [x, y, z],
        1 => [z, y, -x],
        2 => [-x, y, -z],
        3 => [-z, y, x],
        _ => unreachable!(),
    }
}
fn box_c1(b: Bounds, turn: u8) -> Aabb {
    let a = local(b.min, turn);
    let b = local(b.max, turn);
    aabb(
        std::array::from_fn(|i| a[i].min(b[i])),
        std::array::from_fn(|i| a[i].max(b[i])),
    )
}
fn add(a: Cm, b: Cm) -> Result<Cm, String> {
    let mut out = [0; 3];
    for i in 0..3 {
        out[i] = a[i].checked_add(b[i]).ok_or("coordinate overflow")?;
    }
    Ok(out)
}
fn sub(a: Cm, b: Cm) -> Result<Cm, String> {
    let mut out = [0; 3];
    for i in 0..3 {
        out[i] = a[i].checked_sub(b[i]).ok_or("coordinate overflow")?;
    }
    Ok(out)
}
fn read(path: &Path, max: u64) -> Result<Vec<u8>, String> {
    if fs::metadata(path).map_err(err)?.len() > max {
        return Err(format!("resource limit: {}", path.display()));
    }
    fs::read(path).map_err(err)
}
fn record_path(dir: &Path, name: &str) -> Result<PathBuf, String> {
    if !name.ends_with(".bin")
        || !name
            .bytes()
            .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-' || b == b'.')
    {
        return Err("unsafe A04 record filename".into());
    }
    Ok(dir.join(name))
}
fn number(s: &str) -> Result<i64, String> {
    s.parse().map_err(err)
}

struct Scene {
    parcel: rec::ParcelPlan,
    parcel_hash: Hash,
    natural_y: i64,
    approach: Vec<Cm>,
    natural: Tiles,
    engineered: Tiles,
    grades: Vec<rec::GradeOverlay>,
    graph: rec::HistoryGraph,
}
impl Scene {
    fn load(m: &Manifest, dir: &Path, index: &Path) -> Result<Self, String> {
        let input = String::from_utf8(read(index, 2 * 1024 * 1024)?).map_err(err)?;
        let mut world = None;
        let mut parcel_entry = None;
        let mut graph_entry = None;
        let mut road = None;
        let mut natural_y = None;
        let mut approach = Vec::new();
        let mut natural = Tiles::new();
        let mut engineered = Tiles::new();
        let mut grades = Vec::new();
        let mut files = BTreeSet::new();
        for line in input.lines() {
            let v: Vec<_> = line.split_ascii_whitespace().collect();
            match v.as_slice() {
                ["world", id] if world.is_none() => world = Some(parse_hex::<32>(id)?),
                ["parcel", id, hash] if parcel_entry.is_none() => {
                    parcel_entry = Some((parse_hex::<32>(id)?, parse_hex::<32>(hash)?))
                }
                ["history", id, name, hash] if graph_entry.is_none() => {
                    graph_entry = Some((parse_hex::<32>(id)?, *name, parse_hex::<32>(hash)?))
                }
                ["road", id] if road.is_none() => road = Some(parse_hex::<32>(id)?),
                ["natural_y", y] if natural_y.is_none() => natural_y = Some(number(y)?),
                ["point", x, y, z] if approach.len() < 4096 => {
                    approach.push([number(x)?, number(y)?, number(z)?])
                }
                ["tile", name, hash]
                    if natural.len() + engineered.len() < 512 && files.insert(*name) =>
                {
                    let t = rec::TerrainTile::decode(&read(&record_path(dir, name)?, 4096)?, m)
                        .map_err(err)?;
                    if t.hash(m).map_err(err)? != parse_hex::<32>(hash)?
                        || t.epoch != m.genesis().final_epoch
                    {
                        return Err("A03 terrain hash/epoch mismatch".into());
                    }
                    let key = (t.chunk.cx, t.chunk.cz);
                    let dst = if t.layer == 0 {
                        &mut natural
                    } else {
                        &mut engineered
                    };
                    if dst.insert(key, t).is_some() {
                        return Err("duplicate terrain tile".into());
                    }
                }
                ["grade", name, hash] if grades.len() < 4096 && files.insert(*name) => {
                    let bytes = read(&record_path(dir, name)?, 256)?;
                    if commitment(&bytes) != parse_hex::<32>(hash)? {
                        return Err("A04 grade body hash mismatch".into());
                    }
                    grades.push(rec::GradeOverlay::decode_body(&bytes, m).map_err(err)?);
                }
                _ => return Err(format!("invalid/duplicate S1 handoff line: {line}")),
            }
        }
        if world != Some(m.world_id().bytes()) {
            return Err("A04 WorldId mismatch".into());
        }
        let (pid, parcel_hash) = parcel_entry.ok_or("missing selected parcel")?;
        let parcel = rec::ParcelPlan::decode(&read(&dir.join("selected-parcel.bin"), 4096)?, m)
            .map_err(err)?;
        if parcel.id != pid
            || parcel.hash(m).map_err(err)? != parcel_hash
            || parcel.typology != 1
            || Some(parcel.road) != road
        {
            return Err("selected parcel/hash/road mismatch".into());
        }
        let (hid, graph_name, graph_hash) = graph_entry.ok_or("missing history")?;
        let graph =
            rec::HistoryGraph::decode(&read(&record_path(dir, graph_name)?, 64 * 1024 * 1024)?, m)
                .map_err(err)?;
        if graph.hash(m).map_err(err)? != graph_hash
            || parcel.history != hid
            || graph.region != parcel.region
            || !graph
                .events
                .iter()
                .any(|e| e.id == hid && e.parcel == Some(pid) && e.epoch >= parcel.birth_epoch)
        {
            return Err("selected parcel history lineage/hash mismatch".into());
        }
        let natural_y = natural_y.ok_or("missing natural grade")?;
        if natural_y.checked_add(i64::from(parcel.grade_delta_cm)) != Some(parcel.entrance.y) {
            return Err("A04 natural/engineered entrance mismatch".into());
        }
        if approach.len() < 2 || grades.is_empty() || natural.is_empty() || engineered.is_empty() {
            return Err("missing actual A04 approach or A03 engineered terrain".into());
        }
        if !grades.iter().any(|g| {
            g.parcel == pid && g.delta_cm == parcel.grade_delta_cm && g.epoch == parcel.birth_epoch
        }) {
            return Err("selected parcel grade body missing".into());
        }
        for &p in &approach {
            vec3(p).validate(m).map_err(err)?;
        }
        let last = *approach.last().unwrap();
        let e = cm(parcel.entrance);
        if last[0] != e[0] || last[2] != e[2] || last[1].abs_diff(e[1]) > 5 {
            return Err("actual road approach does not terminate at parcel entrance".into());
        }
        for w in approach.windows(2) {
            let run = w[0][0].abs_diff(w[1][0]) + w[0][2].abs_diff(w[1][2]);
            if run == 0 || run > 150 || w[0][1].abs_diff(w[1][1]) * 1000 > run * 120 {
                return Err("discontinuous or steep A04 road approach".into());
            }
        }
        let scene = Self {
            parcel,
            parcel_hash,
            natural_y,
            approach,
            natural,
            engineered,
            grades,
            graph,
        };
        scene.check_tiles(m)?;
        let lo = scene.parcel.footprint.min;
        let hi = scene.parcel.footprint.max;
        let cx = (lo.x + hi.x).div_euclid(2);
        let cz = (lo.z + hi.z).div_euclid(2);
        if Self::height_from(&scene.natural, cx, cz)? != scene.natural_y {
            return Err("A04 birth anchor disagrees with actual A03 natural tile".into());
        }
        Ok(scene)
    }
    fn check_tiles(&self, m: &Manifest) -> Result<(), String> {
        if self.natural.keys().ne(self.engineered.keys()) {
            return Err("A03 natural/engineered tile sets differ".into());
        }
        for (i, g) in self.grades.iter().enumerate() {
            if self.grades[..i].iter().any(|p| {
                p.min_x < g.max_x && g.min_x < p.max_x && p.min_z < g.max_z && g.min_z < p.max_z
            }) {
                return Err("overlapping A04 grade patches".into());
            }
        }
        for (&(cx, cz), t) in &self.engineered {
            let n = &self.natural[&(cx, cz)];
            for (i, &height) in t.heights.iter().enumerate() {
                let x = t.origin.x + (i % 11) as i64 * 1000;
                let z = t.origin.z + (i / 11) as i64 * 1000;
                let delta = self
                    .grades
                    .iter()
                    .find(|g| {
                        g.epoch <= m.genesis().final_epoch
                            && g.min_x <= x
                            && x < g.max_x
                            && g.min_z <= z
                            && z < g.max_z
                    })
                    .map_or(0, |g| i64::from(g.delta_cm));
                if n.heights[i].checked_add(delta) != Some(height) {
                    return Err(format!("A03 grade sample mismatch at {x},{z}"));
                }
            }
            for tiles in [&self.natural, &self.engineered] {
                let t = &tiles[&(cx, cz)];
                if let Some(other) = tiles.get(&(cx + 1, cz)) {
                    for row in 0..11 {
                        if t.heights[row * 11 + 10] != other.heights[row * 11] {
                            return Err("terrain x seam mismatch".into());
                        }
                    }
                }
                if let Some(other) = tiles.get(&(cx, cz + 1)) {
                    if t.heights[110..121] != other.heights[..11] {
                        return Err("terrain z seam mismatch".into());
                    }
                }
            }
        }
        Ok(())
    }
    // Validation only: evaluate the same two C1 triangles, not a second terrain generator.
    fn height(&self, x: i64, z: i64) -> Result<i64, String> {
        Self::height_from(&self.engineered, x, z)
    }
    fn height_from(tiles: &Tiles, x: i64, z: i64) -> Result<i64, String> {
        let key = (x.div_euclid(10_000), z.div_euclid(10_000));
        let t = tiles
            .get(&key)
            .ok_or_else(|| format!("missing A03 terrain tile {key:?}"))?;
        let lx = x.rem_euclid(10_000);
        let lz = z.rem_euclid(10_000);
        let i = (lz / 1000 * 11 + lx / 1000) as usize;
        let u = i128::from(lx % 1000);
        let v = i128::from(lz % 1000);
        let [a, b, c, d] = [i, i + 1, i + 11, i + 12].map(|i| i128::from(t.heights[i]));
        let numerator = if u + v <= 1000 {
            a * 1000 + (b - a) * u + (c - a) * v
        } else {
            d * 1000 + (c - d) * (1000 - u) + (b - d) * (1000 - v)
        };
        i64::try_from(numerator.div_euclid(1000)).map_err(err)
    }
    fn check_route_coverage(&self) -> Result<(), String> {
        for &p in &self.approach {
            for dx in [-30, 0, 30] {
                for dz in [-30, 0, 30] {
                    self.height(p[0] + dx, p[2] + dz)?;
                }
            }
            if self.height(p[0], p[2])?.abs_diff(p[1]) > 15 {
                return Err("A04 approach disagrees with actual A03 triangle surface".into());
            }
        }
        let e = cm(self.parcel.entrance);
        if self.height(e[0], e[2])?.abs_diff(e[1]) > 5 {
            return Err("entrance/terrain triangle threshold mismatch".into());
        }
        Ok(())
    }
}

fn place(
    m: &Manifest,
    p: &rec::ParcelPlan,
    natural_y: i64,
) -> Result<(BuildingPlan, Cm, u8, Cm), String> {
    let lo = cm(p.footprint.min);
    let hi = cm(p.footprint.max);
    let entry = cm(p.entrance);
    let x = (lo[0] + hi[0]).div_euclid(2);
    let z = (lo[2] + hi[2]).div_euclid(2);
    let anchor = [x, natural_y, z];
    vec3(anchor).validate(m).map_err(err)?;
    let width = 1400_i64;
    let (origin, turn) = match (entry[0], entry[2]) {
        (a, b) if a == x && b == lo[2] => ([x - width / 2, entry[1], b + 400], 0),
        (a, b) if a == lo[0] && b == z => ([a + 400, entry[1], z + width / 2], 1),
        (a, b) if a == x && b == hi[2] => ([x + width / 2, entry[1], b - 400], 2),
        (a, b) if a == hi[0] && b == z => ([a - 400, entry[1], z - width / 2], 3),
        _ => return Err("S1 requires centered entrance on parcel boundary".into()),
    };
    let mut plan = generate(SiteFixture {
        parcel: 101,
        sections: 1,
        width: width as i32,
    })?;
    if p.grade_delta_cm > 15 {
        plan.solids.push(Solid {
            id: "101/approach-foundation".into(),
            material: "concrete",
            bounds: Bounds {
                min: [-100, -400, -p.grade_delta_cm],
                max: [width as i32 + 100, 0, -15],
            },
        });
    }
    validate(&plan)?;
    for s in &plan.solids {
        let b = box_c1(s.bounds, turn);
        let a = add(origin, cm(b.min))?;
        let d = add(origin, cm(b.max))?;
        vec3(a).validate(m).map_err(err)?;
        vec3(d).validate(m).map_err(err)?;
        if [0, 2].into_iter().any(|i| a[i] < lo[i] || d[i] > hi[i]) {
            return Err("building outside historical footprint".into());
        }
    }
    Ok((plan, origin, turn, anchor))
}

struct Keys<'a> {
    manifest: &'a Manifest,
    anchor: Cm,
    birth: u32,
    seen: BTreeSet<Hash>,
}
impl Keys<'_> {
    fn make(&mut self, stage: Stage, parent: Hash, label: &str) -> Result<Hash, String> {
        let id = ObjectKey {
            stage,
            parent,
            anchor: vec3(self.anchor),
            birth_epoch: self.birth,
            slot: slots::slot(stage, label)?,
        }
        .id(self.manifest)
        .map_err(err)?
        .bytes();
        if id == ZERO || !self.seen.insert(id) {
            return Err("duplicate semantic ID".into());
        }
        Ok(id)
    }
}
fn role(s: &Solid) -> u16 {
    if s.id.contains("foundation") || s.id.contains("footing") {
        6
    } else if s.id.contains("rail-") || s.id.contains("parapet-") {
        5
    } else if s.id.contains("-step-") || s.id.contains("half-landing") {
        3
    } else if s.id.contains("/floor/9/roof-") {
        4
    } else if s.id.contains("/panel/") {
        1
    } else {
        2
    }
}
fn material(s: &Solid) -> Result<rec::MaterialId, String> {
    match s.material {
        "concrete" => Ok(rec::MaterialId::Concrete),
        "metal" => Ok(rec::MaterialId::Steel),
        _ => Err("unknown material".into()),
    }
}
fn union(lo: &mut Cm, hi: &mut Cm, b: Aabb) {
    for i in 0..3 {
        lo[i] = lo[i].min(cm(b.min)[i]);
        hi[i] = hi[i].max(cm(b.max)[i]);
    }
}
struct Output {
    plan: rec::BuildingPlan,
    source: Hash,
    colliders: Vec<rec::Collider>,
    room_ids: BTreeMap<String, Hash>,
}
fn project(m: &Manifest, s: &Scene) -> Result<Output, String> {
    let p = &s.parcel;
    let (plan, origin, turn, anchor) = place(m, p, s.natural_y)?;
    let mut keys = Keys {
        manifest: m,
        anchor,
        birth: p.birth_epoch,
        seen: BTreeSet::new(),
    };
    let id = keys.make(Stage::Building, p.id, "panel-nine/v1")?;
    let mut components = Vec::new();
    let mut lo = [i64::MAX; 3];
    let mut hi = [i64::MIN; 3];
    for solid in &plan.solids {
        let component = keys.make(Stage::Component, id, &solid.id)?;
        let bounds = box_c1(solid.bounds, turn);
        union(&mut lo, &mut hi, bounds);
        components.push(rec::Component {
            id: component,
            role: role(solid),
            material: material(solid)?,
            bounds,
        });
    }
    components.sort_by_key(|c| c.id);
    let mut room_ids = BTreeMap::new();
    let mut rooms = Vec::new();
    for r in &plan.rooms {
        let room_id = keys.make(Stage::Room, id, &r.id)?;
        room_ids.insert(r.id.clone(), room_id);
        let bounds = box_c1(r.bounds, turn);
        union(&mut lo, &mut hi, bounds);
        rooms.push(rec::Room {
            id: room_id,
            bounds,
        });
    }
    rooms.sort_by_key(|r| r.id);
    let mut portals = Vec::new();
    for e in &plan.portals {
        let from = *room_ids.get(&e.from).unwrap_or(&ZERO);
        let to = *room_ids.get(&e.to).unwrap_or(&ZERO);
        if from == ZERO && to == ZERO {
            continue;
        }
        if from == to {
            return Err("portal self edge".into());
        }
        let (kind, opening) = if let Some(name) = &e.opening {
            let opening = plan
                .openings
                .iter()
                .find(|o| o.id == *name)
                .ok_or("opening missing")?;
            (1, box_c1(opening.bounds, turn))
        } else {
            let stair = plan.nodes[&e.from][2] != plan.nodes[&e.to][2];
            let mut a = [i64::MAX; 3];
            let mut b = [i64::MIN; 3];
            for &q in &e.waypoints {
                let v = local(q, turn);
                union(
                    &mut a,
                    &mut b,
                    aabb(
                        [v[0] - 30, v[1], v[2] - 30],
                        [v[0] + 30, v[1] + 175, v[2] + 30],
                    ),
                );
            }
            (if stair { 2 } else { 4 }, aabb(a, b))
        };
        let name = format!("{}->{}", e.from, e.to);
        let mut waypoints = vec![vec3(local(plan.nodes[&e.from], turn))];
        waypoints.extend(e.waypoints.iter().map(|&q| vec3(local(q, turn))));
        waypoints.push(vec3(local(plan.nodes[&e.to], turn)));
        portals.push(rec::Portal {
            id: keys.make(Stage::Portal, id, &name)?,
            from,
            to,
            opening,
            kind,
            blocked: false,
            waypoints,
        });
    }
    portals.sort_by_key(|p| p.id);
    let canonical = rec::BuildingPlan {
        id,
        parcel: p.id,
        history: p.history,
        origin: vec3(origin),
        bounds: aabb(lo, hi),
        typology: 1,
        floors: 9,
        components,
        rooms,
        portals,
    };
    let bytes = canonical.encode(m).map_err(err)?;
    let decoded = rec::BuildingPlan::decode(&bytes, m).map_err(err)?;
    if decoded != canonical {
        return Err("A01 BuildingPlan roundtrip mismatch".into());
    }
    let source = decoded.hash(m).map_err(err)?;
    let mut colliders = Vec::new();
    for c in &decoded.components {
        let col = rec::Collider {
            id: keys.make(Stage::Collider, c.id, "aabb")?,
            component: c.id,
            source_hash: source,
            origin: decoded.origin,
            shape: 0,
            bounds: c.bounds,
            vertices: vec![],
        };
        let bytes = col.encode(m).map_err(err)?;
        if rec::Collider::decode(&bytes, m).map_err(err)? != col {
            return Err("A01 Collider roundtrip mismatch".into());
        }
        colliders.push(col);
    }
    colliders.sort_by_key(|c| c.id);
    Ok(Output {
        plan: decoded,
        source,
        colliders,
        room_ids,
    })
}

fn path(plan: &rec::BuildingPlan, from: Hash, to: Hash) -> Result<Vec<Cm>, String> {
    let mut seen = BTreeSet::from([from]);
    let mut queue = VecDeque::from([from]);
    let mut prev = BTreeMap::<Hash, (Hash, usize, bool)>::new();
    while let Some(node) = queue.pop_front() {
        if node == to {
            break;
        }
        for (i, p) in plan.portals.iter().enumerate().filter(|(_, p)| !p.blocked) {
            let (next, forward) = if p.from == node {
                (p.to, true)
            } else if p.to == node {
                (p.from, false)
            } else {
                continue;
            };
            if seen.insert(next) {
                prev.insert(next, (node, i, forward));
                queue.push_back(next);
            }
        }
    }
    let mut edges = Vec::new();
    let mut node = to;
    while node != from {
        let &(parent, index, forward) = prev.get(&node).ok_or("unreachable canonical room")?;
        edges.push((index, forward));
        node = parent;
    }
    let mut points = Vec::new();
    for (index, forward) in edges.into_iter().rev() {
        let p = &plan.portals[index];
        if forward {
            points.extend(p.waypoints.iter().copied().map(cm));
        } else {
            points.extend(p.waypoints.iter().rev().copied().map(cm));
        }
    }
    points.dedup();
    Ok(points)
}
struct Phase {
    name: &'static str,
    points: Vec<Cm>,
}
fn route(s: &Scene, o: &Output) -> Result<Vec<Phase>, String> {
    let origin = cm(o.plan.origin);
    let mut road = Vec::new();
    for &p in &s.approach {
        road.push(sub(p, origin)?);
    }
    let apartment = *o
        .room_ids
        .get("101/section/0/floor/1/left-front")
        .ok_or("apartment absent")?;
    let basement = *o
        .room_ids
        .get("101/section/0/floor/-1/left-front")
        .ok_or("basement absent")?;
    let roof = *o
        .room_ids
        .get("101/section/0/floor/9/left")
        .ok_or("roof absent")?;
    let hall = *o
        .room_ids
        .get("101/section/0/floor/0/hall")
        .ok_or("hall absent")?;
    let landing = *o
        .room_ids
        .get("101/section/0/floor/1/landing")
        .ok_or("landing absent")?;
    let entry = path(&o.plan, ZERO, hall)?;
    let stairs = path(&o.plan, hall, landing)?;
    let apartment_path = path(&o.plan, landing, apartment)?;
    let mut leave = path(&o.plan, apartment, ZERO)?;
    leave.extend(road.iter().rev().copied());
    let mut roof_up = road.clone();
    roof_up.extend(path(&o.plan, ZERO, roof)?);
    let mut roof_down = path(&o.plan, roof, ZERO)?;
    roof_down.extend(road.iter().rev().copied());
    let mut basement_down = road.clone();
    basement_down.extend(path(&o.plan, ZERO, basement)?);
    let mut basement_up = path(&o.plan, basement, ZERO)?;
    basement_up.extend(road.iter().rev().copied());
    Ok(vec![
        Phase {
            name: "street",
            points: road,
        },
        Phase {
            name: "entry",
            points: entry,
        },
        Phase {
            name: "stairs",
            points: stairs,
        },
        Phase {
            name: "apartment",
            points: apartment_path,
        },
        Phase {
            name: "return",
            points: leave,
        },
        Phase {
            name: "road-roof",
            points: roof_up,
        },
        Phase {
            name: "roof-road",
            points: roof_down,
        },
        Phase {
            name: "road-basement",
            points: basement_down,
        },
        Phase {
            name: "basement-road",
            points: basement_up,
        },
    ])
}
fn write_route(dir: &Path, phases: &[Phase]) -> Result<(), String> {
    let mut csv = String::from("phase,waypoint,x_cm,y_cm,z_cm\n");
    for p in phases {
        for (i, &[x, y, z]) in p.points.iter().enumerate() {
            writeln!(csv, "{},{i},{x},{y},{z}", p.name).unwrap();
        }
    }
    fs::write(dir.join("route-plan.csv"), csv).map_err(err)
}

struct Catalog {
    plan: Hash,
    tiles: BTreeMap<Chunk, Hash>,
}
fn walk(
    m: &Manifest,
    s: &Scene,
    o: &Output,
    catalog: &Catalog,
    phases: &[Phase],
    dir: &Path,
) -> Result<(), String> {
    s.check_route_coverage()?;
    let frame = physics::Frame {
        origin: cm(o.plan.origin),
        horizontal_limit: m.genesis().l,
        vertical_limit: m.genesis().v,
    };
    let colliders: Vec<_> = o
        .colliders
        .iter()
        .map(|c| physics::Collider {
            id: c.id,
            component: c.component,
            source_hash: c.source_hash,
            origin: cm(c.origin),
            shape: c.shape,
            min: cm(c.bounds.min),
            max: cm(c.bounds.max),
            vertices: vec![],
        })
        .collect();
    let portals: Vec<_> = o
        .plan
        .portals
        .iter()
        .map(|p| physics::Portal {
            id: p.id,
            from: p.from,
            to: p.to,
            min: cm(p.opening.min),
            max: cm(p.opening.max),
            kind: p.kind,
            blocked: p.blocked,
            waypoints: p.waypoints.iter().copied().map(cm).collect(),
        })
        .collect();
    let mut tiles = Vec::new();
    let world_id = m.world_id().bytes();
    for (&key, t) in &s.engineered {
        let hash = t.hash(m).map_err(err)?;
        let render_hash = *catalog
            .tiles
            .get(&key)
            .ok_or("missing A02 actual terrain batch")?;
        tiles.push(sim::TileInput {
            world: world_id,
            render_hash,
            tile: physics::TerrainTile {
                chunk: [key.0, key.1],
                origin: cm(t.origin),
                source_hash: hash,
                step_cm: t.step_cm,
                heights: t.heights.clone().try_into().map_err(|_| "tile samples")?,
                material: t.material as u16,
                layer: t.layer,
                epoch: t.epoch,
            },
        });
    }
    let origin = cm(o.plan.origin);
    let components = o
        .plan
        .components
        .iter()
        .map(|c| sim::Component {
            id: c.id,
            material: c.material as u16,
            min: cm(c.bounds.min),
            max: cm(c.bounds.max),
        })
        .collect();
    let mut simulation = sim::SceneInput {
        world: world_id,
        render_world: world_id,
        frame,
        spawn: s.approach[0],
        final_epoch: m.genesis().final_epoch,
        plan_world: world_id,
        plan_hash: o.source,
        render_plan_hash: catalog.plan,
        plan_origin: origin,
        components,
        colliders,
        portals,
        tiles,
    }
    .build()
    .map_err(err)?;
    let start = frame.local(origin, phases[0].points[0]).map_err(err)?;
    let at = simulation.player().position();
    if (at.0 - start.0).hypot(at.2 - start.2) > 0.1 || (at.1 - start.1).abs() > 0.2 {
        return Err("A07 spawn moved away from road".into());
    }
    let mut trace =
        String::from("phase,tick,waypoint,x_m,y_m,z_m,target_x,target_y,target_z,grounded\n");
    let mut status = String::new();
    for p in phases {
        if p.name == "road-basement" {
            // A07 extrudes the real terrain triangles downwards. A buried
            // basement waypoint is not traversable until A03 has a real cut.
            for &q in p.points.iter().filter(|q| q[1] < -100) {
                let global = add(origin, q)?;
                let surface = s.height(global[0], global[2])?;
                if surface > global[1] + 5 {
                    let reason = format!(
                        "BLOCKED: A03 surface {surface} cm covers basement feet {global:?}; no excavation record\n"
                    );
                    fs::write(dir.join("basement-route-status.txt"), &reason).map_err(err)?;
                    return Err(reason);
                }
            }
        }
        let mut reached = 0;
        for (i, &q) in p.points.iter().enumerate() {
            let target = frame.local(origin, q).map_err(err)?;
            let mut ok = false;
            for _ in 0..1800 {
                let before = simulation.player().position();
                let dx = target.0 - before.0;
                let dz = target.2 - before.2;
                let distance = dx.hypot(dz);
                writeln!(
                    trace,
                    "{},{},{i},{:.5},{:.5},{:.5},{:.5},{:.5},{:.5},{}",
                    p.name,
                    simulation.player().ticks(),
                    before.0,
                    before.1,
                    before.2,
                    target.0,
                    target.1,
                    target.2,
                    simulation.player().grounded()
                )
                .unwrap();
                if distance < 0.08
                    && (before.1 - target.1).abs() < 0.34
                    && simulation.player().grounded()
                {
                    ok = true;
                    break;
                }
                let scale = distance.max(0.06);
                let old_tick = simulation.player().ticks();
                if !simulation.advance(
                    16_666_667,
                    Input {
                        x: dx / scale,
                        z: dz / scale,
                        ..Input::default()
                    },
                    true,
                    [0, 0],
                    false,
                ) {
                    break;
                }
                let after = simulation.player().position();
                if simulation.player().recovery_count() != 0
                    || simulation.player().ticks() != old_tick + 1
                    || (after.0 - before.0).hypot(after.2 - before.2) > 0.20
                    || (after.1 - before.1).abs() > 0.40
                {
                    break; // Reject discontinuous recovery/teleport-sized movement.
                }
            }
            if !ok {
                break;
            }
            reached += 1;
        }
        let target = frame
            .local(origin, *p.points.last().ok_or("empty phase")?)
            .map_err(err)?;
        let at = simulation.player().position();
        let passed = reached == p.points.len()
            && (at.1 - target.1).abs() < 0.05
            && (at.0 - target.0).hypot(at.2 - target.2) < 0.10
            && simulation.player().grounded();
        writeln!(
            status,
            "{}: {} {}/{} at {:?}",
            p.name,
            if passed { "PASS" } else { "FAIL" },
            reached,
            p.points.len(),
            at
        )
        .unwrap();
        fs::write(dir.join("a07-trace.csv"), &trace).map_err(err)?;
        fs::write(dir.join("route-status.txt"), &status).map_err(err)?;
        if !passed {
            return Err(format!(
                "A07 continuous route failed: {} waypoint {reached}/{} at {:?}, recoveries={}",
                p.name,
                p.points.len(),
                at,
                simulation.player().recovery_count()
            ));
        }
        let checkpoint = match p.name {
            "return" => Some("base-route-status.txt"),
            "roof-road" => Some("roof-route-status.txt"),
            "basement-road" => Some("basement-route-status.txt"),
            _ => None,
        };
        if let Some(name) = checkpoint {
            fs::write(
                dir.join(name),
                format!(
                    "PASS: continuous round trip, ticks={}, recoveries={}\n",
                    simulation.player().ticks(),
                    simulation.player().recovery_count()
                ),
            )
            .map_err(err)?;
        }
    }
    Ok(())
}

fn write_pack(path: &Path, records: impl IntoIterator<Item = Vec<u8>>) -> Result<(), String> {
    let mut bytes = Vec::new();
    for record in records {
        bytes.extend(u32::try_from(record.len()).map_err(err)?.to_le_bytes());
        bytes.extend(record);
        if bytes.len() > 64 * 1024 * 1024 {
            return Err("record pack too large".into());
        }
    }
    fs::write(path, bytes).map_err(err)
}
fn export(m: &Manifest, s: &Scene, o: &Output, dir: &Path) -> Result<(), String> {
    fs::create_dir_all(dir).map_err(err)?;
    fs::write(dir.join("building.c1"), o.plan.encode(m).map_err(err)?).map_err(err)?;
    if o.plan.hash(m).map_err(err)? != o.source {
        return Err("plan changed after projection".into());
    }
    let by_id: BTreeMap<_, _> = o.plan.components.iter().map(|c| (c.id, c)).collect();
    for c in &o.colliders {
        let source = by_id.get(&c.component).ok_or("orphan collider")?;
        if c.source_hash != o.source || c.origin != o.plan.origin || c.bounds != source.bounds {
            return Err("collider source mismatch".into());
        }
    }
    write_pack(
        &dir.join("colliders.c1pack"),
        o.colliders
            .iter()
            .map(|c| c.encode(m).map_err(err))
            .collect::<Result<Vec<_>, _>>()?,
    )?;
    write_pack(
        &dir.join("portals.c1pack"),
        o.plan
            .portals
            .iter()
            .map(|p| p.encode(m).map_err(err))
            .collect::<Result<Vec<_>, _>>()?,
    )?;
    let mut csv = String::from("component,role,material,min_x,min_y,min_z,max_x,max_y,max_z\n");
    for c in &o.plan.components {
        let [x, y, z] = cm(c.bounds.min);
        let [a, b, d] = cm(c.bounds.max);
        writeln!(
            csv,
            "{},{},{},{x},{y},{z},{a},{b},{d}",
            hex(&c.id),
            c.role,
            c.material as u16
        )
        .unwrap();
    }
    fs::write(dir.join("mesh-source.csv"), csv).map_err(err)?;
    let mut csv=String::from("id,component,source_hash,origin_x,origin_y,origin_z,shape,min_x,min_y,min_z,max_x,max_y,max_z\n");
    for c in &o.colliders {
        let [x, y, z] = cm(c.bounds.min);
        let [a, b, d] = cm(c.bounds.max);
        let [ox, oy, oz] = cm(c.origin);
        writeln!(
            csv,
            "{},{},{},{ox},{oy},{oz},{},{x},{y},{z},{a},{b},{d}",
            hex(&c.id),
            hex(&c.component),
            hex(&c.source_hash),
            c.shape
        )
        .unwrap();
    }
    fs::write(dir.join("colliders-c1.csv"), csv).map_err(err)?;
    fs::write(dir.join("metadata.txt"),format!("world={}\nbuilding={}\nparcel={}\nparcel_hash={}\nhistory={}\nhistory_graph_hash={}\nsource_hash={}\norigin={:?}\nterrain=actual-engineered-records\n",hex(&m.world_id().bytes()),hex(&o.plan.id),hex(&o.plan.parcel),hex(&s.parcel_hash),hex(&o.plan.history),hex(&s.graph.hash(m).map_err(err)?),hex(&o.source),cm(o.plan.origin))).map_err(err)?;
    Ok(())
}
fn canonical_mesh(batch: &render::MeshBatch) -> Result<rec::MeshBatch, String> {
    Ok(rec::MeshBatch {
        chunk: ChunkKey {
            cx: batch.chunk[0],
            cz: batch.chunk[1],
        },
        source_hash: batch.source_hash,
        origin: vec3(batch.origin),
        lod: batch.lod,
        vertices: batch
            .vertices
            .iter()
            .map(|v| {
                Ok(rec::MeshVertex {
                    x: v.cm[0],
                    y: v.cm[1],
                    z: v.cm[2],
                    material: rec::MaterialId::try_from(v.material as u16).map_err(err)?,
                })
            })
            .collect::<Result<Vec<_>, String>>()?,
        indices: batch.indices.clone(),
        spans: batch
            .spans
            .iter()
            .map(|s| rec::MeshSpan {
                first_index: s.first_index,
                count: s.count,
                component: s.component,
            })
            .collect(),
    })
}
fn batches(m: &Manifest, s: &Scene, o: &Output, dir: &Path) -> Result<Catalog, String> {
    let limits = render::Limits {
        horizontal: m.genesis().l,
        vertical: m.genesis().v,
    };
    let origin = cm(o.plan.origin);
    let mut solids = Vec::new();
    let mut chunks = BTreeSet::new();
    for c in &o.plan.components {
        let min = add(origin, cm(c.bounds.min))?;
        let max = add(origin, cm(c.bounds.max))?;
        for x in min[0].div_euclid(10_000)..=(max[0] - 1).div_euclid(10_000) {
            for z in min[2].div_euclid(10_000)..=(max[2] - 1).div_euclid(10_000) {
                chunks.insert([x, z]);
            }
        }
        solids.push(render::WorldSolid {
            id: c.id,
            material: render::MaterialId::try_from(c.material as u16).map_err(err)?,
            min,
            max,
        });
    }
    let mut obj =
        String::from("# A05 actual C1 BuildingPlan via A02 clipped meshes; meters, Y up\n");
    let mut obj_base = 0u32;
    let mut catalog=String::from("kind,chunk_x,chunk_z,origin_x,origin_y,origin_z,source_hash,mesh_hash,record,gpu_material,vertices,indices,spans\n");
    let mut write = |kind: &str, batch: render::MeshBatch, expected: Hash| -> Result<(), String> {
        if batch.source_hash != expected {
            return Err("A02 source_hash mismatch".into());
        }
        let canonical = canonical_mesh(&batch)?;
        let bytes = canonical.encode(m).map_err(err)?;
        if rec::MeshBatch::decode(&bytes, m).map_err(err)? != canonical {
            return Err("A01 MeshBatch roundtrip mismatch".into());
        }
        let mesh_hash = canonical.hash(m).map_err(err)?;
        if kind == "building" {
            writeln!(obj, "# source_hash {}", hex(&expected)).unwrap();
            for v in &batch.vertices {
                let p = add(batch.origin, v.cm.map(i64::from))?;
                let [x, y, z] = sub(p, origin)?;
                writeln!(
                    obj,
                    "v {:.2} {:.2} {:.2}",
                    x as f64 / 100.0,
                    y as f64 / 100.0,
                    z as f64 / 100.0
                )
                .unwrap();
            }
            for span in &batch.spans {
                writeln!(obj, "g {}", hex(&span.component)).unwrap();
                for i in
                    (span.first_index as usize..(span.first_index + span.count) as usize).step_by(3)
                {
                    let a = obj_base + batch.indices[i] + 1;
                    let b = obj_base + batch.indices[i + 1] + 1;
                    let c = obj_base + batch.indices[i + 2] + 1;
                    writeln!(obj, "f {a} {b} {c}").unwrap();
                }
            }
            obj_base = obj_base
                .checked_add(u32::try_from(batch.vertices.len()).map_err(err)?)
                .ok_or("OBJ index overflow")?;
        }
        let [x, z] = batch.chunk;
        let [ox, oy, oz] = batch.origin;
        let stem = format!("{kind}-{x}-{z}");
        let record = format!("{stem}.c1");
        let gpu_file = format!("{stem}.f32le");
        fs::write(dir.join(&record), bytes).map_err(err)?;
        let gpu = batch.to_gpu_material(expected, limits).map_err(err)?;
        let mut bytes = Vec::with_capacity(gpu.len() * 4);
        for f in gpu {
            bytes.extend(f.to_le_bytes());
        }
        fs::write(dir.join(&gpu_file), bytes).map_err(err)?;
        writeln!(
            catalog,
            "{kind},{x},{z},{ox},{oy},{oz},{},{},{record},{gpu_file},{},{},{}",
            hex(&expected),
            hex(&mesh_hash),
            batch.vertices.len(),
            batch.indices.len(),
            batch.spans.len()
        )
        .unwrap();
        Ok(())
    };
    let mut plan_source = None;
    for chunk in chunks {
        let base = [chunk[0] * 10_000, origin[1], chunk[1] * 10_000];
        if let Some(batch) =
            render::clip_solids(chunk, base, o.source, &solids, limits).map_err(err)?
        {
            plan_source = Some(batch.source_hash);
            write("building", batch, o.source)?;
        }
    }
    let mut tile_sources = BTreeMap::new();
    let mut terrain_index = String::from("chunk_x,chunk_z,source_hash,record\n");
    for (&(x, z), t) in &s.engineered {
        let hash = t.hash(m).map_err(err)?;
        let name = format!("terrain-{x}-{z}.tile.c1");
        fs::write(dir.join(&name), t.encode(m).map_err(err)?).map_err(err)?;
        writeln!(terrain_index, "{x},{z},{},{name}", hex(&hash)).unwrap();
        let tile = render::TerrainTile {
            chunk: [x, z],
            epoch: t.epoch,
            layer: t.layer,
            origin: cm(t.origin),
            step_cm: t.step_cm,
            heights: t.heights.clone().try_into().map_err(|_| "tile samples")?,
            material: render::MaterialId::try_from(t.material as u16).map_err(err)?,
        };
        // Terrain span references the tile source hash until A00 finalizes terrain component identity.
        let batch = tile.mesh(hash, hash, 0, limits).map_err(err)?;
        if batch.indices != rec::TerrainTile::indices() {
            return Err("A02/A01 terrain triangle mismatch".into());
        }
        tile_sources.insert((x, z), batch.source_hash);
        write("terrain", batch, hash)?;
    }
    fs::write(dir.join("terrain-tiles.csv"), terrain_index).map_err(err)?;
    fs::write(dir.join("mesh-batches.csv"), catalog).map_err(err)?;
    fs::write(dir.join("building.obj"), obj).map_err(err)?;
    Ok(Catalog {
        plan: plan_source.ok_or("no A02 building mesh")?,
        tiles: tile_sources,
    })
}

fn floor_svgs(o: &Output, dir: &Path) -> Result<(), String> {
    let lo = cm(o.plan.bounds.min);
    let hi = cm(o.plan.bounds.max);
    let width = hi[0] - lo[0] + 300;
    let depth = hi[2] - lo[2] + 300;
    for floor in -1..=9 {
        let cut = floor * 270 + 100;
        let mut svg = format!(
            r##"<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="750" viewBox="{} {} {width} {depth}"><rect x="{}" y="{}" width="{width}" height="{depth}" fill="#24282a"/><text x="{}" y="{}" fill="#ddd" font-size="35">C1 actual plan / floor {floor}</text>"##,
            lo[0] - 150,
            lo[2] - 150,
            lo[0] - 150,
            lo[2] - 150,
            lo[0],
            lo[2] - 70
        );
        for room in &o.plan.rooms {
            let [x, y, z] = cm(room.bounds.min);
            let [a, b, d] = cm(room.bounds.max);
            if y <= cut && cut < b {
                write!(svg,r##"<rect x="{x}" y="{z}" width="{}" height="{}" fill="#a2aaa8" stroke="#52595b" stroke-width="2"/>"##,a-x,d-z).unwrap();
            }
        }
        for component in &o.plan.components {
            let [x, y, z] = cm(component.bounds.min);
            let [a, b, d] = cm(component.bounds.max);
            if y <= cut && cut < b {
                write!(
                    svg,
                    r##"<rect x="{x}" y="{z}" width="{}" height="{}" fill="#3c4447"/>"##,
                    a - x,
                    d - z
                )
                .unwrap();
            }
        }
        for p in &o.plan.portals {
            if p.kind != 1 {
                continue;
            }
            let [x, y, z] = cm(p.opening.min);
            let [a, b, d] = cm(p.opening.max);
            if y <= cut && cut < b {
                let fill = if p.blocked { "#ad4545" } else { "#e6b66e" };
                write!(
                    svg,
                    r##"<rect x="{x}" y="{z}" width="{}" height="{}" fill="{fill}"/>"##,
                    a - x,
                    d - z
                )
                .unwrap();
            }
        }
        svg.push_str("</svg>");
        fs::write(dir.join(format!("floor-{floor}.svg")), svg).map_err(err)?;
    }
    fs::write(dir.join("index.html"), include_str!("../viewer.html")).map_err(err)?;
    Ok(())
}

fn write_browser_inputs(
    m: &Manifest,
    s: &Scene,
    o: &Output,
    catalog: &Catalog,
    phases: &[Phase],
    dir: &Path,
) -> Result<(), String> {
    let world = hex(&m.world_id().bytes());
    let source = hex(&o.source);
    let origin = cm(o.plan.origin);
    let mut json = format!(
        r#"{{"worldId":"{world}","origin":{origin:?},"horizontalLimit":{},"verticalLimit":{},"finalEpoch":{},"spawn":{:?},"plan":{{"worldId":"{world}","sourceHash":"{source}","origin":{origin:?},"components":["#,
        m.genesis().l,
        m.genesis().v,
        m.genesis().final_epoch,
        s.approach[0]
    );
    for (i, c) in o.plan.components.iter().enumerate() {
        if i != 0 {
            json.push(',');
        }
        write!(
            json,
            r#"{{"id":"{}","material":{},"min":{:?},"max":{:?}}}"#,
            hex(&c.id),
            c.material as u16,
            cm(c.bounds.min),
            cm(c.bounds.max)
        )
        .unwrap();
    }
    json.push_str(r#"],"portals":["#);
    for (i, p) in o.plan.portals.iter().enumerate() {
        if i != 0 {
            json.push(',');
        }
        let points: Vec<_> = p.waypoints.iter().copied().map(cm).collect();
        write!(json,r#"{{"id":"{}","from":"{}","to":"{}","min":{:?},"max":{:?},"kind":{},"blocked":{},"waypoints":{points:?}}}"#,hex(&p.id),hex(&p.from),hex(&p.to),cm(p.opening.min),cm(p.opening.max),p.kind,p.blocked).unwrap();
    }
    json.push_str(r#"]},"colliders":["#);
    for (i, c) in o.colliders.iter().enumerate() {
        if i != 0 {
            json.push(',');
        }
        write!(json,r#"{{"id":"{}","component":"{}","sourceHash":"{}","origin":{:?},"shape":{},"min":{:?},"max":{:?},"vertices":[]}}"#,hex(&c.id),hex(&c.component),hex(&c.source_hash),cm(c.origin),c.shape,cm(c.bounds.min),cm(c.bounds.max)).unwrap();
    }
    json.push_str(r#"],"tiles":["#);
    for (i, (&(x, z), t)) in s.engineered.iter().enumerate() {
        if i != 0 {
            json.push(',');
        }
        let h = t.hash(m).map_err(err)?;
        if catalog.tiles.get(&(x, z)) != Some(&h) {
            return Err("browser terrain source mismatch".into());
        }
        write!(json,r#"{{"worldId":"{world}","sourceHash":"{}","chunk":[{x},{z}],"origin":{:?},"epoch":{},"layer":{},"stepCm":{},"material":{},"heights":{:?}}}"#,hex(&h),cm(t.origin),t.epoch,t.layer,t.step_cm,t.material as u16,t.heights).unwrap();
    }
    json.push_str("]}");
    fs::write(dir.join("physics-scene.json"), json).map_err(err)?;
    let mut json = format!(
        r#"{{"worldId":"{world}","planHash":"{}","tileHashes":{{"#,
        hex(&catalog.plan)
    );
    for (i, (&(x, z), h)) in catalog.tiles.iter().enumerate() {
        if i != 0 {
            json.push(',');
        }
        write!(json, r#""{x},{z}":"{}""#, hex(h)).unwrap();
    }
    json.push_str("}}");
    // Native A02 adapter output, NOT proof of uploaded GPU buffers.
    fs::write(dir.join("renderer-sources-native.json"), json).map_err(err)?;
    for (name, selected) in [
        ("route.json", &phases[..5]),
        ("route-extra.json", &phases[5..]),
    ] {
        let mut json = String::from("[");
        let mut first = true;
        for phase in selected {
            for (i, &p) in phase.points.iter().enumerate() {
                if !first {
                    json.push(',');
                }
                first = false;
                let global = add(origin, p)?;
                let strict = i + 1 == phase.points.len();
                write!(
                    json,
                    r#"{{"phase":"{}","feet":{global:?},"strict":{strict}}}"#,
                    phase.name
                )
                .unwrap();
            }
        }
        json.push(']');
        fs::write(dir.join(name), json).map_err(err)?;
    }
    Ok(())
}

fn main() -> Result<(), String> {
    let args: Vec<_> = std::env::args_os().skip(1).map(PathBuf::from).collect();
    if args.len() != 6 {
        return Err(
            "usage: s1 MANIFEST.bin GENERATOR.txt PARAMS.txt RECORDS_DIR HANDOFF.tsv OUT_DIR"
                .into(),
        );
    }
    let m = Manifest::decode(&read(&args[0], 160)?).map_err(err)?;
    m.verify_generator(&read(&args[1], 2 * 1024 * 1024)?)
        .map_err(err)?;
    m.verify_parameters(&read(&args[2], 2 * 1024 * 1024)?)
        .map_err(err)?;
    if m.genesis().namespace != *b"STRATA-S1-DEV001" || m.genesis().final_epoch != 6 {
        return Err("not shared S1 dev manifest".into());
    }
    let dir = &args[5];
    fs::create_dir_all(dir).map_err(err)?;
    let result = (|| {
        let s = Scene::load(&m, &args[3], &args[4])?;
        fs::write(dir.join("manifest.bin"), m.encode()).map_err(err)?;
        let o = project(&m, &s)?;
        export(&m, &s, &o, dir)?;
        floor_svgs(&o, dir)?;
        let phases = route(&s, &o)?;
        write_route(dir, &phases)?;
        let catalog = batches(&m, &s, &o, dir)?;
        write_browser_inputs(&m, &s, &o, &catalog, &phases, dir)?;
        walk(&m, &s, &o, &catalog, &phases, dir)
    })();
    fs::write(
        dir.join("s1-status.txt"),
        match &result {
            Ok(()) => "PASS: all nine physical phases\n".into(),
            Err(e) => format!("FAIL: {e}\n"),
        },
    )
    .map_err(err)?;
    result
}
