//! Internal diagnostic-only constructor for an exact, already verified replacement mesh.
//! No source record is mutated; the original target's closed solid is never built.
use crate::{c1::{append_terrain,triangle,Error,Frame,TerrainTile},V,World};
use std::collections::BTreeSet;

/// Exact source mesh higher-dimensional roles are verified by the caller:
/// top and bed faces are provided in C1 upward X/Y/Z winding; vertical boundary
/// faces are the exposed side of the natural column, not additional solids.
pub fn build(frame:Frame, tiles:&[TerrainTile], target:[i64;2], top:&[[V;3]], bed:&[[V;3]])->Result<World,Error>{
    if tiles.len()!=4 || top.len()!=230 || bed.len()!=14 || frame.origin!=[0;3] || target!=[-9,5]{
        return Err(Error::UnsupportedShape);
    }
    let mut keys=BTreeSet::new();
    let mut solids=Vec::new();
    let mut deepest=None;
    for t in tiles{
        if !keys.insert(t.chunk) || t.layer!=0 {return Err(Error::SourceMismatch);}
        if t.chunk==target{
            if t.material!=1 || t.step_cm!=1000 {return Err(Error::SourceMismatch);}
            deepest=t.heights.into_iter().min();
        }else{
            append_terrain(frame,t,t.source_hash,&mut solids)?;
        }
    }
    if solids.len()!=600 || keys!=BTreeSet::from([[-10,5],[-9,4],[-9,5],[-8,5]]) {return Err(Error::SourceMismatch);}
    let bottom=deepest.ok_or(Error::SourceMismatch)? as f64/100.-50.;
    for (a,mat) in [(top,1),(bed,2)] {
        for &[a,b,c] in a{
            let projected=(b.2-a.2)*(c.0-a.0)-(b.0-a.0)*(c.2-a.2);
            if projected<=0. || [a,b,c].into_iter().any(|p| !p.valid() ||
                !(-900. ..= -800.).contains(&p.0) || !(500. ..=600.).contains(&p.2) || p.1<=bottom) {
                return Err(Error::Bounds);
            }
            let mut s=triangle(a,b,c,bottom);
            s.material=mat;
            solids.push(s);
        }
    }
    Ok(World::new(solids,vec![]))
}

pub fn build_unified(frame:Frame,tiles:&[TerrainTile],top:&[[V;3]],bed:&[[V;3]])->Result<World,Error>{
    if !(4..=8).contains(&tiles.len()) || top.len()!=230 || bed.len()!=14 || frame.origin!=[0;3]{
        return Err(Error::UnsupportedShape);
    }
    let mut keys=BTreeSet::new();let mut out=Vec::new();let mut deepest=None;
    for t in tiles{
        if !keys.insert(t.chunk)||t.layer!=0||t.material!=1{return Err(Error::SourceMismatch);}
        if t.chunk==[-9,5]{deepest=t.heights.into_iter().min();}
        else{append_terrain(frame,t,t.source_hash,&mut out)?;}
    }
    if ![[-9,5],[-10,5],[-9,4],[-8,5]].iter().all(|p|keys.contains(p)){
        return Err(Error::SourceMismatch);
    }
    let bottom=deepest.ok_or(Error::SourceMismatch)? as f64/100.-50.;
    for (group,mat) in [(top,1),(bed,2)]{
        for &[a,b,c] in group{
            let positive=(b.2-a.2)*(c.0-a.0)-(b.0-a.0)*(c.2-a.2);
            if positive<=0.||[a,b,c].into_iter().any(|p|!p.valid()||
              !(-900. ..=-800.).contains(&p.0)||!(500. ..=600.).contains(&p.2)||p.1<=bottom){
                return Err(Error::Bounds);
            }
            let mut s=triangle(a,b,c,bottom);s.material=mat;out.push(s);
        }
    }
    Ok(World::new(out,vec![]))
}
