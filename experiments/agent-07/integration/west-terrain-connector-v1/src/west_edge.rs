//! Unfrozen DEV WTC1: authenticate unchanged A03 on-demand Nature/water and original C1
//! before adding any collision. Never manufacture a C1 record, water floor, or building.
use std::collections::BTreeMap;
use serde_json::Value;
use strata_a07_controller::c1::TerrainTile;
use strata_core::commitment;
use crate::{Result,parse_hex};

pub(super) fn overlap(x:f64,z:f64)->bool{(-1099.65..=-1080.).contains(&x)&&(400.35..=599.65).contains(&z)}
fn water_clear(raw:&[u8],expected:&str)->Result<()> {
    if commitment(raw)!=parse_hex(expected)? {return Err("WTCWaterSource");}
    let v:Value=serde_json::from_slice(raw).map_err(|_|"WTCWaterSource")?;
    let rect=[-140000i64,40000,-110000,60000];
    let overlaps=|l:i64,t:i64,r:i64,b:i64|l<=rect[2]&&r>=rect[0]&&t<=rect[3]&&b>=rect[1];
    let mut bounds=vec![];
    for vertex in v["vertices_rational_cm"].as_array().ok_or("WTCWaterVertices")? {
        let c=vertex.as_array().filter(|a|a.len()==4).ok_or("WTCWaterVertex")?;
        let den=c[2].as_i64().filter(|n|(1..=1_000_000_000).contains(n)).ok_or("WTCWaterRatio")?;
        let rr=|n:&Value|->Result<[i64;2]>{let i=n.as_str().ok_or("WTCWaterRatio")?.parse::<i64>().map_err(|_|"WTCWaterRatio")?;
            Ok([i.div_euclid(den), i.div_euclid(den)+i64::from(i.rem_euclid(den)!=0)])};
        bounds.push([rr(&c[0])?,rr(&c[1])?]);
    }
    for tri in v["triangles"].as_array().ok_or("WTCWaterTopology")? {
        let a=tri.as_array().filter(|a|a.len()==4).ok_or("WTCWaterIndex")?;
        // Fourth field is a kind enum, NOT a fourth vertex.
        let mut l=i64::MAX;let mut t=l;let mut r=i64::MIN;let mut b=r;
        for v in &a[..3]{let &[[x,x1],[z,z1]]=bounds.get(v.as_u64().ok_or("WTCWaterIndex")? as usize).ok_or("WTCWaterIndex")?;
            l=l.min(x);r=r.max(x1);t=t.min(z);b=b.max(z1);}
        if overlaps(l,t,r,b){return Err("WTCWaterShore");}
    }
    for edge in v["channel_edges"].as_array().ok_or("WTCWaterChannel")?{
        let a=edge.as_array().filter(|a|a.len()==10).ok_or("WTCWaterChannel")?;
        let n=|i:usize|a[i].as_i64().ok_or("WTCWaterChannel");
        let (x,z,xx,zz,w)=(n(0)?,n(2)?,n(3)?,n(5)?,n(6)?);
        if !(1..=65_535).contains(&w)||(xx-x).abs()>10_000||(zz-z).abs()>10_000{return Err("WTCWaterReach");}
        if overlaps(x.min(xx)-w,z.min(zz)-w,x.max(xx)+w,z.max(zz)+w){return Err("WTCWetChannel");}
    } Ok(())
}
pub(super) fn geometry(tiles:&BTreeMap<[i64;2],TerrainTile>,nature:&[u8],water:&[u8],south:&[u8])->Result<[[i64;31];21]>{
    if nature.len()!=53860||commitment(nature)!=parse_hex("8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7")?{return Err("WTCNatureSource");}
    // Bounds to any other owning page exceed max edge reach (one 100m source
    // step + max encoded 655.35m halfwidth). South at z0 is not that far.
    water_clear(water,"08c8f8573d3cee36028b6fa09117b5237dc079fc35665c690adde27f4cd772a4")?;
    water_clear(south,"184350c58919f86c0de93b6af43eade7e1dbea2418c0dd4b5a181e7fed82d241")?;
    let get=|x:usize,z:usize|->Result<i64>{
        let p=&nature[68+32*(z*41+x)..][..32];
        if p[30]!=0||p[31]!=0||p[22]!=0||p[23]!=0||i32::from_le_bytes(p[4..8].try_into().unwrap())!=i32::MIN{return Err("WTCWetOrUnresolvedRecord");}
        Ok(i32::from_le_bytes(p[..4].try_into().unwrap()) as i64)
    };
    let mut out=[[i64::MIN;31];21];let mut mismatch=0;let mut maximum=0;
    for z in 0..2{let old=tiles.get(&[-11,4+z as i64]).ok_or("WTCLegacySeam")?;
        for x in 0..3{let i=26+x;let j=4+z;
            let (a,b,c,d)=(get(i,j)?,get(i+1,j)?,get(i,j+1)?,get(i+1,j+1)?);
            for dz in 0..=10{for dx in 0..=10{
                let xx=dx as i64;let zz=dz as i64;
                let precise=if xx+zz<=10{a*(10-xx-zz)+b*xx+c*zz}else{b*(10-zz)+c*(10-xx)+d*(xx+zz-10)};
                // One 10m shoulder; all further west samples are exactly the A03 planes.
                let y=if 10*x+dx==30{
                    let v=old.heights[dz*11]*10;
                    if v!=precise && (z==0||dz!=0){mismatch+=1;}
                    maximum=maximum.max((precise-v).abs());
                    if v!=precise.div_euclid(10)*10{return Err("WTCLegacyNeighbor");} v
                }else{precise};
                let dest=&mut out[z*10+dz][x*10+dx];if *dest!=i64::MIN && *dest!=y{return Err("WTCInternalSeam");} *dest=y;
            }}
        }
    }
    if mismatch!=16||maximum!=8||out.iter().flatten().any(|&v|v==i64::MIN){return Err("WTCEdgeReceipt");}
    Ok(out)
}
