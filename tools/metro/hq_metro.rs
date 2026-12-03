//! HQ integration of the existing A03 and A04 producers. Not a new world generator.
#[allow(dead_code)]
#[path = "../../strata-history/src/organic.rs"]
mod organic;
#[path = "hq_economy.rs"]
mod economy;
use organic::{Ground, Mode, Planner, Point, Town, Window};
use std::collections::{BTreeMap,BTreeSet};
use std::fmt::Write as _;
use std::{env, fs, path::Path};
use strata_core::{commitment, hex};
use strata_terrain::successor::{MapTile, Nature};

const REGION: i64 = 400_000;
const DEMAND: [u32; 7] = [0, 400, 2_500, 7_000, 14_000, 20_000, 4_000];
const SEED: [u8; 32] = [
    0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15,
    16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31,
];
fn ground(tile: &MapTile, (x,z): Point) -> Result<Ground,String> {
    let v=tile.ground(x,z).map_err(|e|format!("{e:?}"))?;
    Ok(Ground{y_cm:i64::from(v.height_cm),
        // An unresolved basin is not permission to build a bridge.
        water:v.standing_water||v.channel_candidate||v.flags&2!=0,
        flood:v.flood_risk,suitability:v.suitability,slope:v.slope_permille})
}
fn distance(a:Point,b:Point)->u64 {
    let x=a.0.abs_diff(b.0);let z=a.1.abs_diff(b.1);
    (x*x+z*z).isqrt()
}
fn points(p:&[Point])->String {
    p.iter().map(|(x,z)|format!("{x},{z}")).collect::<Vec<_>>().join(";")
}
fn site(tile:&MapTile,center:Point)->Result<Option<Point>,String>{
    let mut best=None;
    for dx in -7i64..=7 {
        for dz in -7i64..=7 {
            let p=(center.0+dx*10_000,center.1+dz*10_000);
            let g=ground(tile,p)?;
            if g.water||g.slope>120||g.flood>=800||g.suitability<=100 {continue}
            let score=(u64::from(1000-g.suitability)*20+u64::from(g.slope)*30+distance(center,p)/100,p);
            if best.is_none_or(|x|score<x){best=Some(score);}
        }
    }
    Ok(best.map(|(_,p)|p))
}
fn interpolate(a:Point,b:Point,n:i64,d:i64)->Point {
    (a.0+(b.0-a.0)*n/d,a.1+(b.1-a.1)*n/d)
}
fn clear(tile:&MapTile,path:&[Point],grade:u64)->Result<bool,String>{
    for pair in path.windows(2){
        let len=distance(pair[0],pair[1]);
        if len==0 {continue}
        let n=len.div_ceil(1000).max(1) as i64;
        let mut last=None;
        for i in 0..=n{
            let p=interpolate(pair[0],pair[1],i,n);
            let g=ground(tile,p)?;
            if g.water||g.flood>=800 {return Ok(false)}
            if let Some((q,y))=last{
                if g.y_cm.abs_diff(y)*1000>distance(q,p).max(1)*grade {return Ok(false)}
            }
            last=Some((p,g.y_cm));
        }
    }
    Ok(true)
}
/// Round directional Dijkstra bends with integer quadratic transitions.
/// Only admit the rounded proposal after a new terrain centerline check.
/// Width, structural feasibility and grade-separated crossings are separate.
fn round_route(tile:&MapTile,path:&[Point],grade:u64)->Result<(Vec<Point>,usize),String>{
    if path.len()<3 {return Ok((path.to_vec(),0))}
    let mut out=vec![path[0]];
    let mut bends=0;
    for w in path.windows(3){
        let (a,b,c)=(w[0],w[1],w[2]);
        let ab=(b.0-a.0,b.1-a.1);let bc=(c.0-b.0,c.1-b.1);
        let l1=distance(a,b) as i64;let l2=distance(b,c) as i64;
        if l1==0||l2==0||ab.0*bc.1==ab.1*bc.0{out.push(b);continue}
        let cut=5000.min(l1/4).min(l2/4);
        let p=interpolate(b,a,cut,l1);let q=interpolate(b,c,cut,l2);
        let mut curve=vec![p];
        for i in 1i64..=12{
            let j=12-i;
            curve.push(((j*j*p.0+2*j*i*b.0+i*i*q.0)/144,
                        (j*j*p.1+2*j*i*b.1+i*i*q.1)/144));
        }
        curve.dedup();
        if clear(tile,&curve,grade)?{out.extend(curve);bends+=1}else{out.push(b);}
    }
    out.push(*path.last().unwrap());out.dedup();
    if clear(tile,&out,grade)? {Ok((out,bends))} else {Ok((path.to_vec(),0))}
}
fn main()->Result<(),String>{
    let args:Vec<_>=env::args().skip(1).collect();
    if args.len()!=5{return Err("usage: hq_metro OUT_DIR forward|reverse RX RZ economy|stress".into())}
    let reverse=match args[1].as_str(){"forward"=>false,"reverse"=>true,_=>return Err("order".into())};
    let out=Path::new(&args[0]);fs::create_dir_all(out).map_err(|e|e.to_string())?;
    let nature=Nature::new(SEED);
    let rx:i32=args[2].parse().map_err(|_|"rx")?;
    let rz:i32=args[3].parse().map_err(|_|"rz")?;
    let stress=match args[4].as_str(){"stress"=>true,"economy"=>false,_=>return Err("demand mode".into())};
    let tile=nature.map(rx,rz,0).map_err(|e|format!("{e:?}"))?;
    let origin=(i64::from(rx)*REGION,i64::from(rz)*REGION);
    let mut anchors=Vec::new();
    let mut forecasts=Vec::new();
    for (i,(dx,dz)) in [(0,0),(1,0),(0,1),(1,1)].into_iter().enumerate(){
        let forecast=economy::forecast(&tile,dx as usize,dz as usize);
        forecasts.push(forecast);
        let Some(targets)=(if stress {Some(DEMAND)} else {forecast.map(|f|f.targets)})else{continue};
        let center=(origin.0+dx*200_000+100_000,origin.1+dz*200_000+100_000);
        if let Some(p)=site(&tile,center)?{
            anchors.push((i,dx,dz,p,targets));
        }
    }
    // Same planning context for every coordinate; source tile digest is a
    // separate receipt. The stress scenario has its own identity.
    let mut bytes=nature.context().to_vec();
    let mode:&[u8]=if stress {b"stress-v1"} else {b"economy-v1"};
    bytes.extend_from_slice(mode);
    for x in DEMAND{bytes.extend_from_slice(&x.to_le_bytes());}
    bytes.extend_from_slice(include_bytes!("hq_metro.rs"));
    bytes.extend_from_slice(include_bytes!("hq_economy.rs"));
    bytes.extend_from_slice(include_bytes!("../../strata-history/src/organic.rs"));
    bytes.extend_from_slice(include_bytes!("../src/successor.rs"));
    bytes.extend_from_slice(include_bytes!("../src/successor/water.rs"));
    let ctx=commitment(&bytes);
    let peak_demand:u32=anchors.iter().map(|a|a.4[5]).sum();
    // Bounded halo: a query at an east/south boundary belongs to its
    // half-open neighbor. No independent height or hydrology approximation.
    let mut halo=BTreeMap::new();
    let mut planner=Planner::new(|p:Point|{
        let key=(i32::try_from(p.0.div_euclid(REGION)).map_err(|_|"rx")?,
                 i32::try_from(p.1.div_euclid(REGION)).map_err(|_|"rz")?);
        if key==(rx,rz){return ground(&tile,p)}
        if key.0.abs_diff(rx)>1||key.1.abs_diff(rz)>1{return Err("outside bounded planning halo".into())}
        if let std::collections::btree_map::Entry::Vacant(e)=halo.entry(key){
            e.insert(nature.map(key.0,key.1,0).map_err(|e|format!("{e:?}"))?);
        }
        ground(&halo[&key],p)
    });
    let mut districts=Vec::new();
    let mut indices:Vec<_>=(0..anchors.len()).collect();if reverse{indices.reverse();}
    for i in indices{
        let (id,dx,dz,anchor,targets)=anchors[i];
        let base=(origin.0+dx*200_000,origin.1+dz*200_000);
        // 50m boundary setback leaves room for lots outside the street centerline window.
        let w=Window{min:(base.0+5000,base.1+5000),max:(base.0+195_000,base.1+195_000),step:2500};
        let town=Town{id:id as u8,anchor,population_targets:targets};
        let bearing=(if dx==0{1}else{-1},if dz==0{1}else{-1});
        districts.push(planner.district(ctx,town,w,bearing)?);
    }
    districts.sort_by_key(|d|d.town.id);
    let mut tsv=String::new();
    writeln!(tsv,"H\t{}\t{}\t{rx}\t{rz}\t{peak_demand}\tSCENARIO_NOT_CANONICAL\t{}\t{}",hex(&nature.context()),hex(&ctx),args[4],hex(&commitment(&tile.bytes()))).unwrap();
    for side in 0..4 {
        if let Some(p)=economy::edge_gate(&tile,side){writeln!(tsv,"G\t{side}\t{}",points(&[p])).unwrap();}
    }
    for (id,forecast) in forecasts.iter().enumerate(){
        if let Some(f)=forecast{
            writeln!(tsv,"C\t{id}\t{}\t{}\t{}\t{}\t{}",f.dry,f.fertile,f.ore_cells,f.stone_cells,f.wet).unwrap();
            for (epoch,e) in f.eras.iter().enumerate(){
                writeln!(tsv,"E\t{id}\t{epoch}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",e.food_support,e.farm_jobs,e.extraction_jobs,e.service_jobs,e.extracted,e.ore_remaining,e.unconstrained_people,e.demand).unwrap();
            }
        }
    }
    let mut lots=0usize;let mut streets=0usize;let mut housed=0u32;let mut diagonal=0usize;
    for d in &districts{
        let id=d.town.id;
        writeln!(tsv,"D\t{id}\t{}",points(&[d.town.anchor])).unwrap();
        for f in &d.frames{
            writeln!(tsv,"F\t{id}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",f.epoch,f.population_target,f.housed,f.housing,f.workshop_jobs,f.public_capacity,f.streets,f.lots).unwrap();
            if f.epoch==5{housed+=f.housed;}
        }
        for s in &d.streets{
            diagonal+=usize::from(s.a.0!=s.b.0&&s.a.1!=s.b.1);
            writeln!(tsv,"S\t{id}\t{}\t{}\t{}\t{}",hex(&s.id),s.born,s.width_cm,points(&[s.a,s.b])).unwrap();
        }
        for l in &d.lots{
            writeln!(tsv,"L\t{id}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",hex(&l.id),hex(&l.street),l.born,l.purpose.name(),l.capacity,points(&l.corners),points(&[l.road_attachment,l.entrance])).unwrap();
        }
        lots+=d.lots.len();streets+=d.streets.len();
    }
    // Propose connections between adjacent district anchors. Not admitted
    // transport: full width, lot clearance, rail curvature and junctions remain.
    let w=Window{min:origin,max:(origin.0+390_000,origin.1+390_000),step:10_000};
    let mut road_count=0;let mut curve_count=0;let mut rail_count=0;
    for (a,b) in [(0,1),(0,2),(1,3),(2,3)]{
        let Some(da)=districts.iter().find(|d|d.town.id==a)else{continue};
        let Some(db)=districts.iter().find(|d|d.town.id==b)else{continue};
        if let Some(route)=planner.route(w,da.town.anchor,db.town.anchor,Mode::Road,&BTreeSet::new())?{
            let (rounded,bends)=round_route(&tile,&route.points,120)?;
            writeln!(tsv,"R\t{a}\t{b}\tROAD_PROPOSED\t{bends}\t{}",points(&rounded)).unwrap();
            road_count+=1;curve_count+=bends;
            if rail_count==0{
                if let Some(rail)=planner.rail_proposal(w,&route)?{
                    // Keep the original route reservation disjointness. Rounded rail
                    // needs explicit corridor/curvature revalidation; do not fake it.
                    writeln!(tsv,"R\t{a}\t{b}\tRAIL_PROPOSED\t0\t{}",points(&rail.mainline.points)).unwrap();
                    rail_count+=1;
                }
            }
        }else{writeln!(tsv,"X\t{a}\t{b}\tNO_DRY_GRADE_FEASIBLE_ROUTE").unwrap();}
    }
    // Shared gate is a proposal, not a road until both neighboring
    // regions have an admitted corridor. No synthetic traffic is credited.
    let boundary_window=Window{min:origin,max:(origin.0+REGION,origin.1+REGION),step:10_000};
    for side in 0..4 {
        let Some(gate)=economy::edge_gate(&tile,side)else{continue};
        let mut candidates=districts.iter().collect::<Vec<_>>();
        candidates.sort_by_key(|d|(distance(d.town.anchor,gate),d.town.id));
        let mut connected=false;
        for d in candidates {
            if let Some(route)=planner.route(boundary_window,d.town.anchor,gate,Mode::Road,&BTreeSet::new())?{
                writeln!(tsv,"P\t{side}\t{}\t{}\t{}\t{}",d.town.id,route.length_cm,route.max_grade_permille,points(&route.points)).unwrap();
                connected=true;break;
            }
        }
        if !connected{writeln!(tsv,"Q\t{side}\tUNCONNECTED_GATE").unwrap();}
    }
    let water=nature.water_geometry(&tile).map_err(|e|format!("{e:?}"))?;
    writeln!(tsv,"M\t{}\t{lots}\t{streets}\t{housed}\t{diagonal}\t{road_count}\t{curve_count}\t{rail_count}\t{}\t{}",districts.len(),water.triangles.len(),water.channels.len()).unwrap();
    fs::write(out.join("metro.tsv"),tsv).map_err(|e|e.to_string())?;
    fs::write(out.join("nature.bin"),tile.bytes()).map_err(|e|e.to_string())?;
    fs::write(out.join("water.json"),water.json()).map_err(|e|e.to_string())?;
    println!("Actual planning export: {lots} lots, {streets} streets, housed {housed}/{peak_demand}, {diagonal} diagonal streets, {curve_count} checked curved bends. Not buildings or an accepted game.");
    Ok(())
}
