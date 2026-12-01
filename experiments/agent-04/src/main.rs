use std::cmp::Reverse;
use std::collections::{BTreeSet, BinaryHeap};
use std::fmt::Write as _;
const W: usize = 15;
const H: usize = 9;
const N: usize = W * H;
const MAP: [&str; H] = [
    "....~.....#....",
    ".o..~..o..#..o.",
    "....~.....#....",
    "....~..........",
    "....+..........",
    "....~..........",
    "....~.....#....",
    ".o..~..o..#..o.",
    "....~.....#....",
];
const X_HEIGHT: [i32; W] = [3, 3, 2, 1, 0, 1, 2, 3, 4, 5, 7, 5, 4, 3, 3];
const Y_HEIGHT: [i32; H] = [2, 1, 0, 0, 0, 0, 1, 2, 3];
const ERAS: [&str; 6] = [
    "Settlement",
    "Industrialization",
    "Rail and housing",
    "Expansion",
    "Reconstruction",
    "Decline",
];
type Cell = usize;
fn tile(p: Cell) -> u8 {
    MAP[p / W].as_bytes()[p % W]
}
fn elevation(p: Cell) -> i32 {
    X_HEIGHT[p % W] + Y_HEIGHT[p / W]
}
fn xy(p: Cell) -> (i32, i32) {
    ((p % W) as i32, (p / W) as i32)
}
fn distance(a: Cell, b: Cell) -> u32 {
    let (x, y) = xy(a);
    let (u, v) = xy(b);
    x.abs_diff(u) + y.abs_diff(v)
}
fn land(p: Cell) -> bool {
    matches!(tile(p), b'.' | b'o')
}
fn passable(p: Cell) -> bool {
    land(p) || tile(p) == b'+'
}
fn neighbors(p: Cell) -> Vec<Cell> {
    let (x, y) = xy(p);
    let mut out = Vec::new();
    for dy in -1..=1 {
        for dx in -1..=1 {
            let (u, v) = (x + dx, y + dy);
            if (dx != 0 || dy != 0) && u >= 0 && v >= 0 && u < W as i32 && v < H as i32 {
                out.push(v as usize * W + u as usize);
            }
        }
    }
    out.sort_unstable();
    out
}
fn edge(a: Cell, b: Cell, rail: bool, blocked: &BTreeSet<Cell>) -> Option<u32> {
    if !passable(a) || !passable(b) || blocked.contains(&a) || blocked.contains(&b) {
        return None;
    }
    let (x, y) = xy(a);
    let (u, v) = xy(b);
    let dx = x.abs_diff(u);
    let dy = y.abs_diff(v);
    if dx > 1 || dy > 1 || dx + dy == 0 {
        return None;
    }
    if dx == 1 && dy == 1 {
        let sides = [y as usize * W + u as usize, v as usize * W + x as usize];
        if sides.iter().any(|&p| !land(p) || blocked.contains(&p))
            || tile(a) == b'+'
            || tile(b) == b'+'
        {
            return None;
        }
    }
    let slope = elevation(a).abs_diff(elevation(b));
    if slope > if rail { 2 } else { 4 } {
        return None;
    }
    Some(
        if dx + dy == 2 { 14 } else { 10 }
            + slope * if rail { 16 } else { 6 }
            + if tile(a) == b'+' || tile(b) == b'+' {
                30
            } else {
                0
            },
    )
}
fn route(start: Cell, end: Cell, rail: bool, blocked: &BTreeSet<Cell>) -> Option<Vec<Cell>> {
    if start >= N
        || end >= N
        || !passable(start)
        || !passable(end)
        || blocked.contains(&start)
        || blocked.contains(&end)
    {
        return None;
    }
    let mut dist = [u32::MAX; N];
    let mut prev = [N; N];
    let mut heap = BinaryHeap::new();
    dist[start] = 0;
    heap.push(Reverse((0u32, start)));
    while let Some(Reverse((d, p))) = heap.pop() {
        if d != dist[p] {
            continue;
        }
        if p == end {
            break;
        }
        for q in neighbors(p) {
            if let Some(cost) = edge(p, q, rail, blocked) {
                let nd = d + cost;
                if nd < dist[q] || (nd == dist[q] && p < prev[q]) {
                    dist[q] = nd;
                    prev[q] = p;
                    heap.push(Reverse((nd, q)));
                }
            }
        }
    }
    if dist[end] == u32::MAX {
        return None;
    }
    let mut path = vec![end];
    while *path.last()? != start {
        path.push(prev[*path.last()?]);
    }
    path.reverse();
    Some(path)
}
fn suitability(p: Cell) -> Option<i32> {
    if !land(p) || tile(p) == b'o' {
        return None;
    }
    let water = (0..N)
        .filter(|&q| tile(q) == b'~' || tile(q) == b'+')
        .map(|q| distance(p, q))
        .min()?;
    let ore = (0..N)
        .filter(|&q| tile(q) == b'o')
        .map(|q| distance(p, q))
        .min()?;
    let slope = neighbors(p)
        .into_iter()
        .filter(|&q| land(q))
        .map(|q| elevation(p).abs_diff(elevation(q)))
        .max()
        .unwrap_or(0);
    Some(
        100 - water as i32 * 4
            - ore as i32 * 7
            - slope as i32 * 5
            - if water == 1 { 12 } else { 0 },
    )
}
#[derive(Clone, Debug, PartialEq, Eq)]
struct Road {
    id: u32,
    era: usize,
    kind: &'static str,
    cells: Vec<Cell>,
}
#[derive(Clone, Debug, PartialEq, Eq)]
struct Event {
    id: u32,
    era: usize,
    town: usize,
    cause: &'static str,
    footprint: Cell,
    predecessor: Option<u32>,
    land_use: &'static str,
    typology: &'static str,
    connection: Cell,
    road_id: u32,
    grade: i32,
    decay: u32,
}
#[derive(Clone, Debug, PartialEq, Eq)]
struct Town {
    id: usize,
    site: Cell,
    population: u32,
    employment: u32,
    housing_capacity: u32,
    maintenance: u32,
    migration: i32,
    freight: u32,
    land_availability: u32,
    resource: u32,
}
#[derive(Clone, Debug, PartialEq, Eq)]
struct HistoryGraph {
    roads: Vec<Road>,
    events: Vec<Event>,
    snapshots: Vec<Vec<Town>>,
}
fn sites() -> Vec<Cell> {
    (0..3)
        .map(|band| {
            (0..N)
                .filter(|&p| p % W / 5 == band)
                .filter_map(|p| suitability(p).map(|s| (Reverse(s), p)))
                .min()
                .expect("fixture site")
                .1
        })
        .collect()
}
fn simulate(initial_resource: u32) -> HistoryGraph {
    let sites = sites();
    let empty = BTreeSet::new();
    let mut roads = Vec::new();
    for (i, &site) in sites.iter().enumerate() {
        roads.push(Road {
            id: 10 + i as u32,
            era: 0,
            kind: "settlement_access",
            cells: vec![site],
        });
    }
    for (i, pair) in sites.windows(2).enumerate() {
        for rail in [false, true] {
            let cells = route(pair[0], pair[1], rail, &empty).expect("fixture corridor");
            roads.push(Road {
                id: 100 + i as u32 * 2 + u32::from(rail),
                era: if rail { 2 } else { 1 },
                kind: if rail { "rail" } else { "arterial" },
                cells,
            });
        }
    }
    roads.sort_by_key(|r| (r.era, r.id));
    let reserved: BTreeSet<_> = roads.iter().flat_map(|r| r.cells.iter().copied()).collect();
    let mut occupied = BTreeSet::new();
    let mut towns: Vec<_> = sites
        .iter()
        .enumerate()
        .map(|(id, &site)| Town {
            id,
            site,
            population: 0,
            employment: 0,
            housing_capacity: 0,
            maintenance: 100,
            migration: 0,
            freight: 0,
            land_availability: 0,
            resource: initial_resource,
        })
        .collect();
    let mut events: Vec<Event> = Vec::new();
    let mut snapshots = Vec::new();
    // A region owns three mutually exclusive bands. Frontage is a one-cell street
    // spur from a reserved, already opened road; no building geometry is generated.
    for era in 0..ERAS.len() {
        for t in &mut towns {
            let previous_pop = t.population;
            let extraction = if (1..=4).contains(&era) {
                t.resource.min([0, 24, 32, 28, 12, 0][era])
            } else {
                0
            };
            t.resource -= extraction;
            t.freight = extraction * 3;
            t.employment = if era == 5 {
                t.employment / 5
            } else {
                12 + extraction * 4 + if era >= 2 { 20 } else { 0 }
            };
            let target = if era == 5 {
                previous_pop / 5
            } else {
                t.employment * 2 + 8
            };
            let desired_housing = target.saturating_sub(t.housing_capacity);
            let mut candidates = Vec::new();
            for p in 0..N {
                if p % W / 5 != t.id
                    || tile(p) != b'.'
                    || reserved.contains(&p)
                    || occupied.contains(&p)
                {
                    continue;
                }
                for r in roads
                    .iter()
                    .filter(|r| r.era <= era && r.kind != "rail" && r.kind != "local")
                {
                    for &q in &r.cells {
                        if distance(p, q) == 1 && edge(p, q, false, &empty).is_some() {
                            candidates.push((distance(p, t.site), p, q, r.id));
                        }
                    }
                }
            }
            candidates.sort_unstable();
            let kind = if era == 1 && extraction > 0 {
                Some(("resource extraction and jobs", "industrial", "factory", 0))
            } else if era == 0 {
                Some((
                    "water and mineral access",
                    "residential",
                    "settlement cottages",
                    40,
                ))
            } else if (2..=3).contains(&era) && desired_housing > 0 {
                Some((
                    "housing shortage near transport",
                    "residential",
                    "panel housing",
                    96,
                ))
            } else {
                None
            };
            if let (Some((cause, use_, typology, capacity)), Some(&(_, p, q, _))) =
                (kind, candidates.first())
            {
                occupied.insert(p);
                let road_id = 1000 + p as u32;
                roads.push(Road {
                    id: road_id,
                    era,
                    kind: "local",
                    cells: vec![q, p],
                });
                events.push(Event {
                    id: (era as u32) * 1000 + p as u32,
                    era,
                    town: t.id,
                    cause,
                    footprint: p,
                    predecessor: None,
                    land_use: use_,
                    typology,
                    connection: q,
                    road_id,
                    grade: elevation(q) - elevation(p),
                    decay: 0,
                });
                t.housing_capacity += capacity;
            }
            if era == 4 {
                // Replace only one residential lot; keep early industrial and
                // remaining residential fabric. The footprint identity persists.
                let old = events
                    .iter()
                    .find(|e| e.town == t.id && e.land_use == "residential" && e.era >= 2)
                    .cloned();
                if let Some(old) = old {
                    let p = old.footprint;
                    events.push(Event {
                        id: era as u32 * 1000 + p as u32,
                        era,
                        town: t.id,
                        cause: "densification of served land",
                        predecessor: Some(old.id),
                        typology: "retrofuturist mixed-use complex",
                        ..old
                    });
                    t.housing_capacity += 64;
                }
            }
            t.population = target.min(t.housing_capacity);
            t.migration = t.population as i32 - previous_pop as i32;
            t.maintenance = if era == 5 { 15 } else { 100 };
            if era == 5 {
                // A closure/abandonment event for each still-current footprint.
                let latest: Vec<_> = occupied
                    .iter()
                    .filter_map(|&p| {
                        events
                            .iter()
                            .rev()
                            .find(|e| e.footprint == p && e.town == t.id)
                            .cloned()
                    })
                    .collect();
                for old in latest {
                    events.push(Event {
                        id: era as u32 * 1000 + old.footprint as u32,
                        era,
                        cause: if old.land_use == "industrial" {
                            "market collapse and factory closure"
                        } else {
                            "outmigration and maintenance collapse"
                        },
                        predecessor: Some(old.id),
                        decay: if old.land_use == "industrial" { 90 } else { 75 },
                        ..old
                    });
                }
            }
            t.land_availability = (0..N)
                .filter(|&p| {
                    p % W / 5 == t.id
                        && tile(p) == b'.'
                        && !reserved.contains(&p)
                        && !occupied.contains(&p)
                })
                .count() as u32;
        }
        snapshots.push(towns.clone());
    }
    roads.sort_by_key(|r| (r.era, r.id));
    events.sort_by_key(|e| (e.era, e.id));
    HistoryGraph {
        roads,
        events,
        snapshots,
    }
}
fn opt(v: Option<u32>) -> String {
    v.map(|n| n.to_string()).unwrap_or_else(|| "null".into())
}
fn json(g: &HistoryGraph) -> String {
    let roads = g
        .roads
        .iter()
        .map(|r| {
            format!(
                r#"{{"id":{},"era":{},"kind":"{}","cells":{:?}}}"#,
                r.id, r.era, r.kind, r.cells
            )
        })
        .collect::<Vec<_>>()
        .join(",");
    let events=g.events.iter().map(|e|format!(r#"{{"id":{},"era":{},"town":{},"cause":"{}","footprint":[{}],"predecessor":{},"land_use":"{}","typology":"{}","road_connections":[{{"road_id":{},"cell":{}}}],"engineered_grade_delta":{},"decay_signal":{}}}"#,e.id,e.era,e.town,e.cause,e.footprint,opt(e.predecessor),e.land_use,e.typology,e.road_id,e.connection,e.grade,e.decay)).collect::<Vec<_>>().join(",");
    let snapshots=g.snapshots.iter().enumerate().map(|(era,towns)|{
        let towns=towns.iter().map(|t|format!(r#"{{"id":{},"site":{},"population":{},"employment":{},"housing_capacity":{},"maintenance":{},"migration":{},"freight":{},"land_availability":{},"resource":{}}}"#,t.id,t.site,t.population,t.employment,t.housing_capacity,t.maintenance,t.migration,t.freight,t.land_availability,t.resource)).collect::<Vec<_>>().join(",");
        format!(r#"{{"era":{},"name":"{}","towns":[{}]}}"#,era,ERAS[era],towns)
    }).collect::<Vec<_>>().join(",");
    format!(
        r#"{{"schema":"a04-fixture-v1","width":{},"height":{},"roads":[{}],"events":[{}],"snapshots":[{}]}}"#,
        W, H, roads, events, snapshots
    )
}
fn atlas(g: &HistoryGraph) -> String {
    let mut out=String::from("<!doctype html><meta charset=utf-8><title>STRATA A04 fixture atlas</title><style>body{background:#17191a;color:#ddd;font:16px monospace;max-width:900px;margin:2em auto}pre{line-height:1.2;background:#27292a;padding:1em}table{border-collapse:collapse}td,th{padding:.35em;border:1px solid #666}</style><h1>STRATA / six eras</h1><p>Fixture only. . land, ~ river, + crossing, # barrier, o ore, = road, r rail, H housing, F factory, X decay.</p>");
    for (era, towns) in g.snapshots.iter().enumerate() {
        let mut cells = MAP.concat().into_bytes();
        for r in g.roads.iter().filter(|r| r.era <= era) {
            for &p in &r.cells {
                cells[p] = if r.kind == "rail" { b'r' } else { b'=' };
            }
        }
        for e in g.events.iter().filter(|e| e.era <= era) {
            cells[e.footprint] = if e.decay > 0 {
                b'X'
            } else if e.land_use == "industrial" {
                b'F'
            } else {
                b'H'
            };
        }
        write!(out, "<h2>{}</h2><pre>", ERAS[era]).unwrap();
        for row in cells.chunks(W) {
            writeln!(out, "{}", std::str::from_utf8(row).unwrap()).unwrap();
        }
        out.push_str("</pre><table><tr><th>Town</th><th>Pop</th><th>Jobs</th><th>Housing</th><th>Migration</th><th>Ore</th><th>Maintenance</th></tr>");
        for t in towns {
            write!(out,"<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>",t.id,t.population,t.employment,t.housing_capacity,t.migration,t.resource,t.maintenance).unwrap();
        }
        out.push_str("</table>");
    }
    for t in 0..3 {
        write!(out, "<h2>Location {}: causal history</h2><ol>", t).unwrap();
        for e in g.events.iter().filter(|e| e.town == t) {
            write!(
                out,
                "<li>{}: {} at cell {}: {} (event {}, predecessor {})</li>",
                ERAS[e.era],
                e.typology,
                e.footprint,
                e.cause,
                e.id,
                opt(e.predecessor)
            )
            .unwrap();
        }
        out.push_str("</ol>");
    }
    out
}
fn main() {
    let g = simulate(96);
    match std::env::args().nth(1).as_deref() {
        None | Some("json") => println!("{}", json(&g)),
        Some("atlas") => println!("{}", atlas(&g)),
        _ => {
            eprintln!("usage: strata-history-fixture [json|atlas]");
            std::process::exit(2);
        }
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn fixture_shape() {
        assert!(MAP.iter().all(|r| r.len() == W));
        assert_eq!(sites().len(), 3);
    }
    #[test]
    fn repeatability() {
        for supply in [0, 1, 24, 96, 200] {
            assert_eq!(json(&simulate(supply)), json(&simulate(supply)));
        }
    }
    #[test]
    fn economy_properties() {
        for supply in 0..=120 {
            let g = simulate(supply);
            for town in 0..3 {
                let mut previous = 0;
                let mut resource = supply;
                for s in &g.snapshots {
                    let t = &s[town];
                    assert!(t.population <= t.housing_capacity);
                    assert!(t.resource <= resource);
                    assert_eq!(t.freight, (resource - t.resource) * 3);
                    assert_eq!(t.population as i32 - previous as i32, t.migration);
                    previous = t.population;
                    resource = t.resource;
                }
                assert!(g.snapshots[5][town].population <= g.snapshots[4][town].population);
            }
        }
    }
    #[test]
    fn routing_and_lineage() {
        let g = simulate(96);
        let empty = BTreeSet::new();
        let mut ids = BTreeSet::new();
        for r in &g.roads {
            assert!(r.cells.iter().all(|&p| passable(p)));
            for w in r.cells.windows(2) {
                assert!(edge(w[0], w[1], r.kind == "rail", &empty).is_some());
            }
        }
        for e in &g.events {
            assert!(ids.insert(e.id));
            assert_eq!(tile(e.footprint), b'.');
            let r = g.roads.iter().find(|r| r.id == e.road_id).unwrap();
            assert!(
                r.era <= e.era && r.cells.contains(&e.connection) && r.cells.contains(&e.footprint)
            );
            assert!(g.roads.iter().any(|r| r.kind != "rail"
                && r.kind != "local"
                && r.era <= e.era
                && r.cells.contains(&e.connection)));
            if let Some(id) = e.predecessor {
                let p = g.events.iter().find(|p| p.id == id).unwrap();
                assert!(p.era < e.era);
                assert_eq!(p.footprint, e.footprint);
            } else {
                assert_eq!(
                    g.events
                        .iter()
                        .filter(|p| p.footprint == e.footprint && p.predecessor.is_none())
                        .count(),
                    1
                );
            }
        }
    }
    #[test]
    fn negative_routes() {
        let empty = BTreeSet::new();
        assert!(route(N, 0, false, &empty).is_none());
        assert!(route(4, 0, false, &empty).is_none());
        let blocked = BTreeSet::from([4 + 4 * W]);
        assert!(route(0, 14, false, &blocked).is_none());
        assert!(edge(3, 5 + W, false, &empty).is_none());
    }
    #[test]
    fn no_ore_no_factory() {
        assert!(!simulate(0)
            .events
            .iter()
            .any(|e| e.land_use == "industrial"));
    }
    #[test]
    fn all_three_histories() {
        let g = simulate(96);
        for t in 0..3 {
            assert!(g.events.iter().any(|e| e.town == t && e.era == 0));
            assert!(g
                .events
                .iter()
                .any(|e| e.town == t && e.era == 5 && e.decay > 0));
        }
        assert!(atlas(&g).contains("Location 2"));
    }
}
