//! DEV WTC1 only. Original 10 m terrain stays unmodified, exterior mesh is a disjoint,
//! explicitly derived transition shoulder to precise A03 planes. Caller validates sources.
use crate::{c1::{Error,triangle}, World,V};
impl World {
    /// Input heights are tenths of a centimetre, on a 10m grid from -1400m to -1100m.
    /// No generic mesh upload, no water/structure/ordinary ground impersonation.
    pub fn with_west_terrain_shoulder(mut self, heights:&[[i64;31];21])->Result<Self,Error>{
        if self.solids.is_empty() || self.solids.len()+1200>65536{return Err(Error::ResourceLimit);}
        let mut pts=[[V(0.,0.,0.);31];21];
        let mut bottom=f64::INFINITY;
        for (z,row) in heights.iter().enumerate(){for (x,&y) in row.iter().enumerate(){
            if !(3_00000..=9_00000).contains(&y){return Err(Error::Bounds);}
            let p=V(-1400.+10.*x as f64,y as f64/1000.,400.+10.*z as f64);
            bottom=bottom.min(p.1);pts[z][x]=p;
        }}
        for z in 0..20{for x in 0..30{
            let [a,b,c,d]=[pts[z][x],pts[z][x+1],pts[z+1][x],pts[z+1][x+1]];
            for (p,q,r) in [(a,c,b),(b,c,d)]{
                let mut s=triangle(p,q,r,bottom-50.); s.material=3;self.solids.push(s);
            }
        }} Ok(Self::new(self.solids,self.ladders))
    }
}
