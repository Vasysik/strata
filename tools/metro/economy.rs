//! Economic inputs to the existing A04 organic planner, not a second city generator.
//! Quantities are explicit scenario-model units, not measured historical facts.
//! No imports, jobs or water supply are credited merely because a road is proposed.
use strata_terrain::successor::{Cell, MapTile};

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Era {
    pub food_support: u32,
    pub farm_jobs: u32,
    pub extraction_jobs: u32,
    pub service_jobs: u32,
    pub extracted: u32,
    pub ore_remaining: u32,
    pub unconstrained_people: u32,
    pub demand: u32,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Forecast {
    pub dry: u32,
    pub fertile: u32,
    pub ore_cells: u32,
    pub stone_cells: u32,
    pub wet: u32,
    pub targets: [u32; 7],
    pub eras: [Era; 7],
}
fn dry(c: &Cell) -> bool {
    c.kind == 0 && c.flags & 2 == 0 && c.suitability > 100 && c.flood_risk < 800 && c.slope <= 120
}
/// District windows are scheduling ownership, not a rectangular street grid.
/// Half-open 100m source cells are counted exactly once.
pub fn forecast(tile: &MapTile, dx: usize, dz: usize) -> Option<Forecast> {
    if tile.level != 0 || tile.cells.len() != 1681 || dx > 1 || dz > 1 {
        return None;
    }
    let mut f = Forecast { dry:0, fertile:0, ore_cells:0, stone_cells:0, wet:0,
        targets:[0;7], eras:[Era::default();7] };
    for z in dz*20..(dz+1)*20 {
        for x in dx*20..(dx+1)*20 {
            let c = &tile.cells[z*41+x];
            if dry(c) {
                f.dry += 1;
                f.fertile += u32::from(c.soil == 3);
                f.ore_cells += u32::from(c.resource == 2);
                f.stone_cells += u32::from(c.resource == 1);
            }
            // Source waterways count as a location opportunity only, not a
            // guarantee of potable water or future waterworks.
            f.wet += u32::from(matches!(c.kind,2..=4));
        }
    }
    if f.dry < 8 || f.wet == 0 || f.fertile + f.ore_cells + f.stone_cells < 8 {
        return None;
    }
    // Explicit deterministic scenario assumptions. Extraction consumes a
    // finite local resource proxy. Food and jobs bound demand; decline may
    // follow exhaustion, rather than automatically deleting 80% of residents.
    let mut reserve = f.ore_cells * 240;
    f.eras[0].ore_remaining = reserve;
    for epoch in 1..=6usize {
        let tech = [0,1,2,3,4,5,5][epoch];
        let extraction = if epoch >= 2 { reserve.min(f.ore_cells * [0,0,20,45,65,90,90][epoch]) } else { 0 };
        reserve -= extraction;
        let farm_jobs = (f.fertile * 2 + f.dry / 2).div_ceil(tech.min(3));
        let extraction_jobs = extraction * 2 + if epoch >= 2 { f.stone_cells * 8 } else { 0 };
        let service_jobs = (farm_jobs + extraction_jobs) / 3;
        let food_support = (f.fertile * 32 + f.dry * 4) * tech;
        let unconstrained_people = (farm_jobs + extraction_jobs + service_jobs) * 3;
        // A04 current explicit per-window API limit; retain the raw demand.
        let demand = unconstrained_people.min(food_support).min(20_000);
        f.targets[epoch] = demand;
        f.eras[epoch] = Era { food_support,farm_jobs,extraction_jobs,service_jobs,
            extracted:extraction,ore_remaining:reserve,unconstrained_people,demand };
    }
    Some(f)
}

/// Common-edge crossing opportunity; both neighboring owners read the same
/// globally aligned source samples. Not a constructed transport link.
pub fn edge_gate(tile: &MapTile, side: u8) -> Option<(i64,i64)> {
    if tile.level != 0 || tile.cells.len() != 1681 || side > 3 { return None; }
    let mut best = None;
    for i in 1..40usize {
        let (x,z) = match side { 0=>(0,i),1=>(40,i),2=>(i,0),_=>(i,40) };
        let c=&tile.cells[z*41+x];
        if !dry(c) { continue; }
        let p=((tile.origin.0+x as i64)*10_000,(tile.origin.1+z as i64)*10_000);
        let score=(c.flood_risk,c.slope,1000-c.suitability,p);
        if best.is_none_or(|old|score<old) { best=Some(score); }
    }
    best.map(|s|s.3)
}
#[cfg(test)]
mod tests {
    use super::*;
    use strata_terrain::successor::Nature;
    #[test]
    fn actual_source_demand_and_common_edge() {
        let n=Nature::new(core::array::from_fn(|i|i as u8));
        let a=n.map(0,0,0).unwrap();
        let b=n.map(1,0,0).unwrap();
        assert_eq!(edge_gate(&a,1),edge_gate(&b,0));
        let mut available=0;
        for z in 0..2 {
            for x in 0..2 {
                if let Some(f)=forecast(&a,x,z) {
                    available+=1;
                    assert_eq!(Some(f),forecast(&a,x,z));
                    assert_eq!(f.targets[0],0);
                    for i in 1..=6 {
                        let e=f.eras[i];
                        assert_eq!(f.eras[i-1].ore_remaining,e.ore_remaining+e.extracted);
                        assert_eq!(f.targets[i],e.demand);
                        assert!(e.demand<=e.food_support && e.demand<=e.unconstrained_people);
                    }
                }
            }
        }
        assert!(available>0,"actual source should offer at least one economic opportunity");
    }
}
