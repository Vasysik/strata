//! Non-authoritative engineering assessment for A04 proposals.
//! Never selects a parcel and never creates new canonical terrain.
use std::collections::BTreeMap;
use strata_world::records::TerrainTile;

#[derive(Debug, PartialEq, Eq)]
pub enum Reject {
    Bounds,
    WaterOrFlood,
    CutFill,
    Conflict,
    Access,
}

// Same diagonal and floor rule as the frozen C1 producer; consumes decoded
// vertices, not a second natural height function.
pub fn surface(tile: &TerrainTile, x: i64, z: i64) -> Option<i64> {
    let dx = x.checked_sub(tile.origin.x)?;
    let dz = z.checked_sub(tile.origin.z)?;
    if !(0..10000).contains(&dx) || !(0..10000).contains(&dz) || tile.heights.len() != 121 {
        return None;
    }
    let i = (dz / 1000 * 11 + dx / 1000) as usize;
    let tx = i128::from(dx % 1000);
    let tz = i128::from(dz % 1000);
    let h = |i| i128::from(tile.heights[i]);
    let numerator = if tx + tz <= 1000 {
        h(i) * (1000 - tx - tz) + h(i + 1) * tx + h(i + 11) * tz
    } else {
        h(i + 1) * (1000 - tz) + h(i + 11) * (1000 - tx) + h(i + 12) * (tx + tz - 1000)
    };
    i64::try_from(numerator.div_euclid(1000)).ok()
}

// x,z,declared y,actual y in cm; reject discontinuity, no recovery/fallback.
pub fn access(
    samples: &[(i64, i64, i64, i64)],
    max_slope: u32,
    max_error: u32,
) -> Result<(u64, u64), Reject> {
    if samples.is_empty() || samples.len() > 65536 {
        return Err(Reject::Bounds);
    }
    let mut error = 0;
    let mut slope = 0;
    for &(x, z, y, h) in samples {
        if x.unsigned_abs() > 1_000_000_000_000
            || z.unsigned_abs() > 1_000_000_000_000
            || y.unsigned_abs() > 10_000_000
            || h.unsigned_abs() > 10_000_000
        {
            return Err(Reject::Bounds);
        }
        error = error.max(y.abs_diff(h));
    }
    for w in samples.windows(2) {
        let (a, b) = (w[0], w[1]);
        let dx = a.0.abs_diff(b.0);
        let dz = a.1.abs_diff(b.1);
        // Current C1 approach contract uses rectilinear segments. Refuse
        // diagonal shortcuts, duplicate points and gaps larger than 1m.
        let run = dx + dz;
        if (dx != 0 && dz != 0) || run == 0 || run > 100 {
            return Err(Reject::Access);
        }
        slope = slope.max((a.3.abs_diff(b.3) * 1000).div_ceil(run));
    }
    if error > u64::from(max_error) || slope > u64::from(max_slope) {
        return Err(Reject::Access);
    }
    Ok((error, slope))
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct SiteVertex {
    pub x: i64,
    pub z: i64,
    pub natural_cm: i64,
    pub water: bool,
    pub flood_risk: u16,
}

#[derive(Debug, PartialEq, Eq)]
pub struct CutFill {
    pub pad_cm: i64,
    pub max_cut_cm: u64,
    pub max_fill_cm: u64,
    // Sum of vertex height deltas, NOT a volume estimate.
    pub cut_vertex_cm: u64,
    pub fill_vertex_cm: u64,
}

// Given the complete 10m vertex lattice of an A04 proposed rectangle,
// choose the lower median natural height (minimum L1 earthwork proxy).
// The budget is supplied by the caller; no forced placement or seed shopping.
// This is an assessment, not an accepted overlay record.
pub fn assess_pad(
    vertices: &[SiteVertex],
    rect: [i64; 4],
    budget_cm: u32,
    flood_limit: u16,
) -> Result<CutFill, Reject> {
    let [x0, z0, x1, z1] = rect;
    if vertices.is_empty()
        || vertices.len() > 4096
        || rect
            .iter()
            .any(|v| v.unsigned_abs() > 1_000_000_000_000 || v.rem_euclid(1000) != 0)
        || x1 <= x0
        || z1 <= z0
        || flood_limit > 1000
    {
        return Err(Reject::Bounds);
    }
    let cols = (x1 - x0) / 1000 + 1;
    let rows = (z1 - z0) / 1000 + 1;
    if i128::from(cols) * i128::from(rows) != vertices.len() as i128 {
        return Err(Reject::Bounds);
    }
    let mut ys = Vec::with_capacity(vertices.len());
    for (i, v) in vertices.iter().enumerate() {
        if v.x != x0 + (i as i64 % cols) * 1000
            || v.z != z0 + (i as i64 / cols) * 1000
            || v.natural_cm.unsigned_abs() > 10_000_000
            || v.flood_risk > 1000
        {
            return Err(Reject::Conflict);
        }
        if v.water || v.flood_risk >= flood_limit {
            return Err(Reject::WaterOrFlood);
        }
        ys.push(v.natural_cm);
    }
    ys.sort_unstable();
    let pad = ys[(ys.len() - 1) / 2];
    let mut out = CutFill {
        pad_cm: pad,
        max_cut_cm: 0,
        max_fill_cm: 0,
        cut_vertex_cm: 0,
        fill_vertex_cm: 0,
    };
    for y in ys {
        if y > pad {
            let d = y.abs_diff(pad);
            out.max_cut_cm = out.max_cut_cm.max(d);
            out.cut_vertex_cm += d;
        } else {
            let d = y.abs_diff(pad);
            out.max_fill_cm = out.max_fill_cm.max(d);
            out.fill_vertex_cm += d;
        }
    }
    if out.max_cut_cm.max(out.max_fill_cm) > u64::from(budget_cm) {
        return Err(Reject::CutFill);
    }
    Ok(out)
}

// Provisional street centerline constraint planner. On the fixed 10m lattice,
// intersect each cut/fill interval with the backward-reachable interval from
// the next vertex; choose natural elevation where feasible on a forward pass.
// Fixed junction heights are hard constraints, never independently summed.
pub fn plan_street(
    vertices: &[SiteVertex],
    fixed: &BTreeMap<(i64, i64), i64>,
    budget_cm: u32,
    slope_permille: u32,
    flood_limit: u16,
) -> Result<Vec<(i64, i64, i64)>, Reject> {
    if vertices.len() < 2
        || vertices.len() > 4096
        || budget_cm > 10_000_000
        || slope_permille > 1000
        || flood_limit > 1000
    {
        return Err(Reject::Bounds);
    }
    let rise = i64::from(slope_permille);
    let mut intervals = Vec::with_capacity(vertices.len());
    let mut seen = std::collections::BTreeSet::new();
    for (i, v) in vertices.iter().enumerate() {
        if v.x.unsigned_abs() > 1_000_000_000_000
            || v.z.unsigned_abs() > 1_000_000_000_000
            || v.x.rem_euclid(1000) != 0
            || v.z.rem_euclid(1000) != 0
            || v.natural_cm.unsigned_abs() >= 10_000_000
            || v.flood_risk > 1000
        {
            return Err(Reject::Bounds);
        }
        if !seen.insert((v.x, v.z)) {
            return Err(Reject::Conflict);
        }
        if v.water || v.flood_risk >= flood_limit {
            return Err(Reject::WaterOrFlood);
        }
        if i > 0 {
            let prev = vertices[i - 1];
            let dx = v.x.abs_diff(prev.x);
            let dz = v.z.abs_diff(prev.z);
            if !((dx == 1000 && dz == 0) || (dz == 1000 && dx == 0)) {
                return Err(Reject::Access);
            }
        }
        let mut lo = (v.natural_cm - i64::from(budget_cm)).max(-10_000_000);
        let mut hi = (v.natural_cm + i64::from(budget_cm)).min(9_999_999);
        if let Some(&target) = fixed.get(&(v.x, v.z)) {
            lo = lo.max(target);
            hi = hi.min(target);
        }
        if lo > hi {
            return Err(Reject::CutFill);
        }
        intervals.push((lo, hi));
    }
    for i in (0..intervals.len() - 1).rev() {
        let (lo, hi) = intervals[i + 1];
        intervals[i].0 = intervals[i].0.max(lo - rise);
        intervals[i].1 = intervals[i].1.min(hi + rise);
        if intervals[i].0 > intervals[i].1 {
            return Err(Reject::Access);
        }
    }
    let mut targets = Vec::with_capacity(vertices.len());
    let mut previous: Option<i64> = None;
    for (v, (mut lo, mut hi)) in vertices.iter().zip(intervals) {
        if let Some(y) = previous {
            lo = lo.max(y - rise);
            hi = hi.min(y + rise);
        }
        if lo > hi {
            return Err(Reject::Access);
        }
        let y = v.natural_cm.clamp(lo, hi);
        targets.push((v.x, v.z, y));
        previous = Some(y);
    }
    Ok(targets)
}

// Global vertex ownership: coalesce exact equal constraints, reject any
// conflict before changing the existing plan. No new canonical wire codec.
pub fn merge_targets(
    committed: &mut BTreeMap<(i64, i64), i64>,
    incoming: &[(i64, i64, i64)],
) -> Result<(), Reject> {
    if incoming.len() > 4096 || committed.len() > 65536 {
        return Err(Reject::Bounds);
    }
    let mut additions = BTreeMap::new();
    for &(x, z, y) in incoming {
        if x.unsigned_abs() > 1_000_000_000_000
            || z.unsigned_abs() > 1_000_000_000_000
            || x.rem_euclid(1000) != 0
            || z.rem_euclid(1000) != 0
            || y.unsigned_abs() >= 10_000_000
        {
            return Err(Reject::Bounds);
        }
        if committed.get(&(x, z)).is_some_and(|&old| old != y)
            || additions.insert((x, z), y).is_some_and(|old| old != y)
        {
            return Err(Reject::Conflict);
        }
    }
    let new_count = additions
        .keys()
        .filter(|k| !committed.contains_key(k))
        .count();
    if committed.len() + new_count > 65536 {
        return Err(Reject::Bounds);
    }
    committed.extend(additions);
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn bounded_pad_and_rejections() {
        let mut v = vec![];
        for z in [0, 1000] {
            for x in [-1000, 0] {
                v.push(SiteVertex {
                    x,
                    z,
                    natural_cm: 100 + (x + 1000) / 100 + z / 100,
                    water: false,
                    flood_risk: 0,
                });
            }
        }
        let rect = [-1000, 0, 0, 1000];
        let good = assess_pad(&v, rect, 10, 800).unwrap();
        assert_eq!(
            (good.pad_cm, good.max_cut_cm, good.max_fill_cm),
            (110, 10, 10)
        );
        assert_eq!(assess_pad(&v, rect, 9, 800), Err(Reject::CutFill));
        v[0].water = true;
        assert_eq!(assess_pad(&v, rect, 10, 800), Err(Reject::WaterOrFlood));
        v[0].water = false;
        v.swap(0, 1);
        assert_eq!(assess_pad(&v, rect, 10, 800), Err(Reject::Conflict));
    }
    #[test]
    fn street_constraints_and_atomic_junction() {
        let v: Vec<_> = [0, 300, 0]
            .into_iter()
            .enumerate()
            .map(|(i, y)| SiteVertex {
                x: i as i64 * 1000,
                z: 0,
                natural_cm: y,
                water: false,
                flood_risk: 0,
            })
            .collect();
        let fixed = BTreeMap::from([((0, 0), 0), ((2000, 0), 0)]);
        assert_eq!(plan_street(&v, &fixed, 179, 120, 800), Err(Reject::Access));
        let targets = plan_street(&v, &fixed, 180, 120, 800).unwrap();
        assert_eq!(targets, vec![(0, 0, 0), (1000, 0, 120), (2000, 0, 0)]);
        let mut merged = BTreeMap::new();
        merge_targets(&mut merged, &targets).unwrap();
        merge_targets(&mut merged, &[(1000, 0, 120), (1000, 1000, 90)]).unwrap();
        let before = merged.clone();
        assert_eq!(
            merge_targets(&mut merged, &[(2000, 1000, 0), (1000, 0, 121)]),
            Err(Reject::Conflict)
        );
        assert_eq!(merged, before);
    }
    #[test]
    fn access_checks() {
        assert_eq!(
            access(&[(0, 0, 10, 10), (100, 0, 22, 22)], 120, 5),
            Ok((0, 120))
        );
        assert_eq!(
            access(&[(0, 0, 10, 10), (100, 0, 23, 23)], 120, 5),
            Err(Reject::Access)
        );
        assert_eq!(
            access(&[(0, 0, 10, 10), (100, 0, 16, 10)], 120, 5),
            Err(Reject::Access)
        );
        assert_eq!(
            access(&[(0, 0, 10, 10), (100, 100, 10, 10)], 120, 5),
            Err(Reject::Access)
        );
    }
}
