//! Non-authoritative engineering assessment for A04 proposals.
//! Never selects a parcel and never creates new canonical terrain.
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
    let i = (dz/1000*11+dx/1000) as usize;
    let tx = i128::from(dx%1000);
    let tz = i128::from(dz%1000);
    let h = |i| i128::from(tile.heights[i]);
    let numerator = if tx+tz<=1000 {
        h(i)*(1000-tx-tz)+h(i+1)*tx+h(i+11)*tz
    } else {
        h(i+1)*(1000-tz)+h(i+11)*(1000-tx)+h(i+12)*(tx+tz-1000)
    };
    i64::try_from(numerator.div_euclid(1000)).ok()
}

// x,z,declared y,actual y in cm; reject discontinuity, no recovery/fallback.
pub fn access(samples: &[(i64,i64,i64,i64)], max_slope: u32, max_error: u32) -> Result<(u64,u64),Reject> {
    if samples.is_empty() || samples.len()>65536 {
        return Err(Reject::Bounds);
    }
    let mut error=0;
    let mut slope=0;
    for &(x,z,y,h) in samples {
        if x.unsigned_abs()>1_000_000_000_000 || z.unsigned_abs()>1_000_000_000_000 || y.unsigned_abs()>10_000_000 || h.unsigned_abs()>10_000_000 {
            return Err(Reject::Bounds);
        }
        error=error.max(y.abs_diff(h));
    }
    for w in samples.windows(2) {
        let (a,b)=(w[0],w[1]);
        let dx=a.0.abs_diff(b.0);
        let dz=a.1.abs_diff(b.1);
        // Current C1 approach contract uses rectilinear segments. Refuse
        // diagonal shortcuts, duplicate points and gaps larger than 1m.
        let run=dx+dz;
        if (dx!=0 && dz!=0)||run==0||run>100 {
            return Err(Reject::Access);
        }
        slope=slope.max((a.3.abs_diff(b.3)*1000).div_ceil(run));
    }
    if error>u64::from(max_error)||slope>u64::from(max_slope) {
        return Err(Reject::Access);
    }
    Ok((error,slope))
}

#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub struct SiteVertex {
    pub x:i64,
    pub z:i64,
    pub natural_cm:i64,
    pub water:bool,
    pub flood_risk:u16,
}

#[derive(Debug,PartialEq,Eq)]
pub struct CutFill {
    pub pad_cm:i64,
    pub max_cut_cm:u64,
    pub max_fill_cm:u64,
    // Sum of vertex height deltas, NOT a volume estimate.
    pub cut_vertex_cm:u64,
    pub fill_vertex_cm:u64,
}

// Given the complete 10m vertex lattice of an A04 proposed rectangle,
// choose the lower median natural height (minimum L1 earthwork proxy).
// The budget is supplied by the caller; no forced placement or seed shopping.
// This is an assessment, not an accepted overlay record.
pub fn assess_pad(vertices:&[SiteVertex],rect:[i64;4],budget_cm:u32,flood_limit:u16)->Result<CutFill,Reject>{
    let [x0,z0,x1,z1]=rect;
    if vertices.is_empty()||vertices.len()>4096||rect.iter().any(|v|v.unsigned_abs()>1_000_000_000_000||v.rem_euclid(1000)!=0)||x1<=x0||z1<=z0||flood_limit>1000 {
        return Err(Reject::Bounds);
    }
    let cols=(x1-x0)/1000+1;
    let rows=(z1-z0)/1000+1;
    if i128::from(cols)*i128::from(rows)!=vertices.len() as i128 {
        return Err(Reject::Bounds);
    }
    let mut ys=Vec::with_capacity(vertices.len());
    for (i,v) in vertices.iter().enumerate(){
        if v.x!=x0+(i as i64%cols)*1000||v.z!=z0+(i as i64/cols)*1000||v.natural_cm.unsigned_abs()>10_000_000||v.flood_risk>1000{
            return Err(Reject::Conflict);
        }
        if v.water||v.flood_risk>=flood_limit{
            return Err(Reject::WaterOrFlood);
        }
        ys.push(v.natural_cm);
    }
    ys.sort_unstable();
    let pad=ys[(ys.len()-1)/2];
    let mut out=CutFill{pad_cm:pad,max_cut_cm:0,max_fill_cm:0,cut_vertex_cm:0,fill_vertex_cm:0};
    for y in ys{
        if y>pad{
            let d=y.abs_diff(pad);out.max_cut_cm=out.max_cut_cm.max(d);out.cut_vertex_cm+=d;
        }else{
            let d=y.abs_diff(pad);out.max_fill_cm=out.max_fill_cm.max(d);out.fill_vertex_cm+=d;
        }
    }
    if out.max_cut_cm.max(out.max_fill_cm)>u64::from(budget_cm){return Err(Reject::CutFill);}
    Ok(out)
}

#[cfg(test)]
mod tests{
    use super::*;
    #[test]
    fn bounded_pad_and_rejections(){
        let mut v=vec![];
        for z in [0,1000]{for x in [-1000,0]{v.push(SiteVertex{x,z,natural_cm:100+(x+1000)/100+z/100,water:false,flood_risk:0});}}
        let rect=[-1000,0,0,1000];
        let good=assess_pad(&v,rect,10,800).unwrap();
        assert_eq!((good.pad_cm,good.max_cut_cm,good.max_fill_cm),(110,10,10));
        assert_eq!(assess_pad(&v,rect,9,800),Err(Reject::CutFill));
        v[0].water=true;
        assert_eq!(assess_pad(&v,rect,10,800),Err(Reject::WaterOrFlood));
        v[0].water=false;v.swap(0,1);
        assert_eq!(assess_pad(&v,rect,10,800),Err(Reject::Conflict));
    }
    #[test]
    fn access_checks(){
        assert_eq!(access(&[(0,0,10,10),(100,0,22,22)],120,5),Ok((0,120)));
        assert_eq!(access(&[(0,0,10,10),(100,0,23,23)],120,5),Err(Reject::Access));
        assert_eq!(access(&[(0,0,10,10),(100,0,16,10)],120,5),Err(Reject::Access));
        assert_eq!(access(&[(0,0,10,10),(100,100,10,10)],120,5),Err(Reject::Access));
    }
}
