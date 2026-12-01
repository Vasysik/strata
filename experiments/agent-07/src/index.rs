//! Static 3D uniform-grid broad phase; sorted candidates preserve tie order.
use super::{Solid, V, RADIUS, SKIN};
use std::collections::{BTreeMap, BTreeSet};

type Cell = (i32, i32, i32);
const SIZE: f64 = 4.;
const MAX_CELLS: i64 = 4096;
const MAX_ENTRIES: i64 = 1_000_000;

#[derive(Clone, Debug)]
pub(super) struct Grid {
    cells: BTreeMap<Cell, Vec<usize>>,
    oversized: Vec<usize>,
}

fn cell(p: V) -> Cell {
    (
        (p.0 / SIZE).floor() as i32,
        (p.1 / SIZE).floor() as i32,
        (p.2 / SIZE).floor() as i32,
    )
}

fn count(a: Cell, b: Cell) -> i64 {
    let n = |x: i32, y: i32| i64::from(y) - i64::from(x) + 1;
    n(a.0, b.0)
        .saturating_mul(n(a.1, b.1))
        .saturating_mul(n(a.2, b.2))
}

impl Grid {
    pub(super) fn new(solids: &[Solid]) -> Self {
        let mut grid = Self {
            cells: BTreeMap::new(),
            oversized: vec![],
        };
        let mut entries = 0;
        for (i, solid) in solids.iter().enumerate() {
            let a = cell(solid.lo);
            let b = cell(solid.hi);
            let needed = count(a, b);
            if needed > MAX_CELLS || entries + needed > MAX_ENTRIES {
                grid.oversized.push(i);
                continue;
            }
            entries += needed;
            for x in a.0..=b.0 {
                for y in a.1..=b.1 {
                    for z in a.2..=b.2 {
                        grid.cells.entry((x, y, z)).or_default().push(i);
                    }
                }
            }
        }
        grid
    }

    pub(super) fn candidates(&self, p: V, d: V, h: f64, total: usize) -> Vec<usize> {
        let q = p + d;
        let r = RADIUS + SKIN;
        let a = cell(V(
            p.0.min(q.0) - r,
            p.1.min(q.1) - SKIN,
            p.2.min(q.2) - r,
        ));
        let b = cell(V(
            p.0.max(q.0) + r,
            p.1.max(q.1) + h + SKIN,
            p.2.max(q.2) + r,
        ));
        if count(a, b) > MAX_CELLS {
            return (0..total).collect();
        }
        let mut ids = BTreeSet::new();
        ids.extend(self.oversized.iter().copied());
        for x in a.0..=b.0 {
            for y in a.1..=b.1 {
                for z in a.2..=b.2 {
                    if let Some(bucket) = self.cells.get(&(x, y, z)) {
                        ids.extend(bucket.iter().copied());
                    }
                }
            }
        }
        ids.into_iter().collect()
    }
}
