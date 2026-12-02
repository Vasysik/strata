//! Actual city exporter. Uses A01 DEV codecs and A02 mesh implementation.
use rec::development::{
    self as dev, DevelopmentContext, DevelopmentGeometry, DevelopmentPlan, PreviousConstruction,
    Program,
};
use std::{
    collections::{BTreeMap, BTreeSet},
    fmt::Write as _,
    fs,
    path::Path,
};
use strata_a02::c1 as render;
use strata_architecture::{
    design::{self, Brief, Design, Purpose, Technology},
    district::{District, EventRef, Kind, Lot, Street},
};
use strata_core::{commitment, hex, Hash};
use strata_math::{Aabb, Vec3};
use strata_world::{records as rec, ChunkKey, ObjectKey, Stage};
fn err(e: impl std::fmt::Debug) -> String {
    format!("{e:?}")
}
fn read(p: &Path) -> Result<String, String> {
    fs::read_to_string(p).map_err(err)
}
fn put(p: &Path, b: impl AsRef<[u8]>) -> Result<(), String> {
    fs::write(p, b).map_err(err)
}
fn num<T: std::str::FromStr>(s: &str) -> Result<T, String> {
    s.parse().map_err(|_| format!("number {s}"))
}
fn id(s: &str) -> Result<Hash, String> {
    if s.len() != 64 || !s.is_ascii() {
        return Err("hash length".into());
    }
    let mut h = [0; 32];
    for (i, b) in h.iter_mut().enumerate() {
        *b = u8::from_str_radix(&s[i * 2..i * 2 + 2], 16).map_err(err)?;
    }
    Ok(h)
}
fn v(x: i64, y: i64, z: i64) -> Vec3 {
    Vec3 { x, y, z }
}
fn cm(p: Vec3) -> [i64; 3] {
    [p.x, p.y, p.z]
}
fn add(a: Vec3, b: Vec3) -> Vec3 {
    v(a.x + b.x, a.y + b.y, a.z + b.z)
}
fn p3(c: &[&str]) -> Result<Vec3, String> {
    Ok(v(num(c[0])?, num(c[1])?, num(c[2])?))
}
fn points(s: &str) -> Result<Vec<Vec3>, String> {
    s.split(';')
        .map(|x| {
            let c: Vec<_> = x.split(',').collect();
            if c.len() != 3 {
                return Err("point".into());
            }
            p3(&c)
        })
        .collect()
}
fn purpose(s: &str) -> Result<Purpose, String> {
    Ok(match s {
        "Housing" => Purpose::Housing,
        "Civic" => Purpose::Civic,
        "School" => Purpose::School,
        "Clinic" => Purpose::Clinic,
        "Retail" => Purpose::Retail,
        "Workshop" => Purpose::Workshop,
        "Warehouse" => Purpose::Warehouse,
        _ => return Err("purpose".into()),
    })
}
fn tech(s: &str) -> Result<Technology, String> {
    Ok(match s {
        "LowRise" => Technology::LowRise,
        "Panel" => Technology::Panel,
        "Frame" => Technology::Frame,
        "AdvancedFrame" => Technology::AdvancedFrame,
        _ => return Err("technology".into()),
    })
}
fn kind(s: &str) -> Result<Kind, String> {
    Ok(match s {
        "Worker" => Kind::Worker,
        "PanelFive" => Kind::PanelFive,
        "PanelNine" => Kind::PanelNine,
        "PanelSixteen" => Kind::PanelSixteen,
        "Civic" => Kind::Civic,
        "Industrial" => Kind::Industrial,
        _ => return Err("kind".into()),
    })
}
fn program(s: &str, p: Purpose) -> dev::Purpose {
    match s {
        "heating" => dev::Purpose::Heating,
        "substation" => dev::Purpose::Substation,
        _ => match p {
            Purpose::Housing => dev::Purpose::Housing,
            Purpose::Civic => dev::Purpose::Civic,
            Purpose::School => dev::Purpose::School,
            Purpose::Clinic => dev::Purpose::Clinic,
            Purpose::Retail => dev::Purpose::Retail,
            Purpose::Workshop => dev::Purpose::Workshop,
            Purpose::Warehouse => dev::Purpose::Warehouse,
            Purpose::Heating => dev::Purpose::Heating,
            Purpose::Substation => dev::Purpose::Substation,
        },
    }
}
fn technology(t: Technology) -> dev::Technology {
    match t {
        Technology::LowRise => dev::Technology::LowRise,
        Technology::Panel => dev::Technology::Panel,
        Technology::Frame => dev::Technology::Frame,
        Technology::AdvancedFrame => dev::Technology::AdvancedFrame,
    }
}
struct Request {
    use_kind: String,
    event: Hash,
    epoch: u32,
    parcel: Hash,
    brief: Brief,
    design: Design,
    footprint: Aabb,
    entrance: Vec3,
}
struct Meta {
    previous: Option<PreviousConstruction>,
    state_epoch: u32,
}
fn mesh(b: &render::MeshBatch) -> Result<rec::MeshBatch, String> {
    Ok(rec::MeshBatch {
        chunk: ChunkKey {
            cx: b.chunk[0],
            cz: b.chunk[1],
        },
        source_hash: b.source_hash,
        origin: v(b.origin[0], b.origin[1], b.origin[2]),
        lod: b.lod,
        vertices: b
            .vertices
            .iter()
            .map(|x| {
                Ok(rec::MeshVertex {
                    x: x.cm[0],
                    y: x.cm[1],
                    z: x.cm[2],
                    material: rec::MaterialId::try_from(x.material as u16).map_err(err)?,
                })
            })
            .collect::<Result<Vec<_>, String>>()?,
        indices: b.indices.clone(),
        spans: b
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
fn export(
    ctx: &DevelopmentContext,
    l: &Lot,
    b: strata_architecture::district::BuildingDraft,
    q: &Request,
    meta: &Meta,
    inp: &Path,
    out: &Path,
) -> Result<String, String> {
    let dir = out.join("buildings").join(hex(&l.id));
    fs::create_dir(&dir).map_err(err)?;
    let brief = fs::read(
        inp.join("briefs")
            .join(format!("{}.json", hex(&l.source_building))),
    )
    .map_err(err)?;
    let exterior = b.exterior_components;
    let entry = b.entry_paths;
    let p = DevelopmentPlan {
        plan: b.plan,
        source_building: l.source_building,
        state_event: l.state_event,
        natural_anchor: l.natural_anchor,
        parcel_birth_epoch: l.birth_epoch,
        construction_epoch: l.construction_epoch,
        state_epoch: meta.state_epoch,
        previous: meta.previous.clone(),
        brief_hash: commitment(&brief),
        design_lineage: l.brief.lineage,
        technology: technology(l.brief.technology),
        sections: u16::from(l.design.sections),
        basements: 0,
        gross_area_cm2: l.design.gross_area_cm2,
        programs: vec![Program {
            purpose: program(&q.use_kind, l.brief.purpose),
            capacity: l.design.capacity,
        }],
    };
    let raw = p.encode(ctx).map_err(err)?;
    let decoded = DevelopmentPlan::decode(&raw, ctx).map_err(err)?;
    if decoded != p || decoded.encode(ctx).map_err(err)? != raw {
        return Err("plan roundtrip".into());
    }
    decoded.verify_brief(&brief).map_err(err)?;
    let g = DevelopmentGeometry::new(ctx, &decoded).map_err(err)?;
    let source = g.source_hash();
    put(&dir.join("plan.dev"), raw)?;
    put(&dir.join("brief.json"), brief)?;
    let mut pack = Vec::new();
    let mut ci = String::from("id\tcomponent\thash\tbytes\n");
    let mut components = String::from("id\trole\tmaterial\texterior\tx0\ty0\tz0\tx1\ty1\tz1\n");
    let mut steps = Vec::new();
    let mut solids = Vec::new();
    let mut chunks = BTreeSet::new();
    let m = ctx.manifest();
    for c in &p.plan.components {
        let cid = ObjectKey {
            stage: Stage::Collider,
            parent: c.id,
            anchor: l.natural_anchor,
            birth_epoch: l.construction_epoch,
            slot: 0,
        }
        .id(m)
        .map_err(err)?
        .bytes();
        let col = rec::Collider {
            id: cid,
            component: c.id,
            source_hash: source,
            origin: p.plan.origin,
            shape: 0,
            bounds: c.bounds,
            vertices: vec![],
        };
        let raw = g.encode_collider(&col).map_err(err)?;
        if g.decode_collider(&raw).map_err(err)? != col {
            return Err("collider roundtrip".into());
        }
        writeln!(
            ci,
            "{}\t{}\t{}\t{}",
            hex(&cid),
            hex(&c.id),
            hex(&g.collider_hash(&col).map_err(err)?),
            raw.len()
        )
        .unwrap();
        pack.extend(raw);
        let min = cm(add(p.plan.origin, c.bounds.min));
        let max = cm(add(p.plan.origin, c.bounds.max));
        writeln!(
            components,
            "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
            hex(&c.id),
            c.role,
            c.material as u16,
            u8::from(exterior.contains(&c.id)),
            min[0],
            min[1],
            min[2],
            max[0],
            max[1],
            max[2]
        )
        .unwrap();
        solids.push(render::WorldSolid {
            id: c.id,
            material: render::MaterialId::try_from(c.material as u16).map_err(err)?,
            min,
            max,
        });
        for cx in min[0].div_euclid(10000)..=(max[0] - 1).div_euclid(10000) {
            for cz in min[2].div_euclid(10000)..=(max[2] - 1).div_euclid(10000) {
                chunks.insert([cx, cz]);
            }
        }
        // Approach is the only geometry outside the 400cm setback in front of the building.
        let e = l.entrance;
        let f = l.footprint;
        let (is_step, distance) = if e.x == f.min.x {
            (min[0] >= e.x && max[0] <= e.x + 400, min[0] - e.x)
        } else if e.x == f.max.x {
            (max[0] <= e.x && min[0] >= e.x - 400, e.x - max[0])
        } else if e.z == f.min.z {
            (min[2] >= e.z && max[2] <= e.z + 400, min[2] - e.z)
        } else {
            (max[2] <= e.z && min[2] >= e.z - 400, e.z - max[2])
        };
        if is_step && max[1] <= l.threshold_y {
            steps.push((distance, min, max));
        }
    }
    steps.sort_by_key(|x| x.0);
    let mut st = String::from("x0\tz0\tx1\tz1\ttop\n");
    for (_, a, b) in steps {
        writeln!(st, "{}\t{}\t{}\t{}\t{}", a[0], a[2], b[0], b[2], b[1]).unwrap();
    }
    put(&dir.join("steps.tsv"), st)?;
    put(&dir.join("components.tsv"), components)?;
    put(&dir.join("colliders.pack"), pack)?;
    put(&dir.join("colliders.tsv"), ci)?;
    let mut rooms = String::from("id\tkind\n");
    for (id, kind) in b.room_kinds {
        writeln!(rooms, "{}\t{}", hex(&id), kind).unwrap();
    }
    put(&dir.join("rooms.tsv"), rooms)?;
    let mut portals =
        String::from("id\tfrom\tto\tkind\tblocked\topening_min\topening_max\twaypoints_local_cm\n");
    for p in &p.plan.portals {
        writeln!(
            portals,
            "{}\t{}\t{}\t{}\t{}\t{:?}\t{:?}\t{:?}",
            hex(&p.id),
            hex(&p.from),
            hex(&p.to),
            p.kind,
            p.blocked,
            cm(p.opening.min),
            cm(p.opening.max),
            p.waypoints.iter().map(|&v| cm(v)).collect::<Vec<_>>()
        )
        .unwrap();
    }
    put(&dir.join("portals.tsv"), portals)?;
    let mut paths = String::from("portal\tglobal_path_cm\n");
    for (id, path) in entry {
        writeln!(
            paths,
            "{}\t{:?}",
            hex(&id),
            path.iter().map(|&v| cm(v)).collect::<Vec<_>>()
        )
        .unwrap();
    }
    put(&dir.join("entry-paths.tsv"), paths)?;
    let mut mesh_index =
        String::from("cx\tcz\tpart\thash\trecord\tgpu\tgpu_sha256\tindices\tspans\n");
    let mut coverage = BTreeSet::new();
    let limits = render::Limits {
        horizontal: m.genesis().l,
        vertical: m.genesis().v,
    };
    for part in ["exterior", "interior"] {
        let subset: Vec<_> = solids
            .iter()
            .copied()
            .filter(|s| exterior.contains(&s.id) == (part == "exterior"))
            .collect();
        for [cx, cz] in &chunks {
            let origin = [cx * 10000, p.plan.origin.y, cz * 10000];
            if let Some(b) =
                render::clip_solids([*cx, *cz], origin, source, &subset, limits).map_err(err)?
            {
                for s in &b.spans {
                    coverage.insert(s.component);
                }
                let record = mesh(&b)?;
                let bytes = g.encode_mesh(&record).map_err(err)?;
                if g.decode_mesh(&bytes).map_err(err)? != record {
                    return Err("mesh roundtrip".into());
                }
                let name = format!("{part}-{cx}-{cz}");
                let gpu = b
                    .to_gpu_material(source, limits)
                    .map_err(err)?
                    .iter()
                    .flat_map(|f| f.to_le_bytes())
                    .collect::<Vec<_>>();
                put(&dir.join(format!("{name}.dev")), bytes)?;
                put(&dir.join(format!("{name}.f32le")), &gpu)?;
                writeln!(
                    mesh_index,
                    "{cx}\t{cz}\t{part}\t{}\t{name}.dev\t{name}.f32le\t{}\t{}\t{}",
                    hex(&g.mesh_hash(&record).map_err(err)?),
                    hex(&commitment(&gpu)),
                    record.indices.len(),
                    record.spans.len()
                )
                .unwrap();
            }
        }
    }
    if coverage != p.plan.components.iter().map(|c| c.id).collect() {
        return Err("incomplete mesh coverage".into());
    }
    put(&dir.join("meshes.tsv"), mesh_index)?;
    Ok(format!(
        "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\n",
        hex(&l.id),
        hex(&l.source_building),
        hex(&l.construction),
        hex(&l.state_event),
        hex(&p.plan.id),
        hex(&source),
        p.plan.components.len(),
        p.plan.rooms.len(),
        p.plan.portals.len(),
        q.use_kind
    ))
}
fn main() -> Result<(), String> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    if args.len() != 3 {
        return Err("usage: export INPUT OUT forward|reverse".into());
    }
    let inp = Path::new(&args[0]);
    let out = Path::new(&args[1]);
    let ctx = DevelopmentContext::decode(&fs::read(out.join("context/context.bin")).map_err(err)?)
        .map_err(err)?;
    ctx.verify_inputs(
        &fs::read(inp.join("city.json")).map_err(err)?,
        &fs::read(inp.join("grammar.txt")).map_err(err)?,
    )
    .map_err(err)?;
    let mut req = BTreeMap::new();
    let mut report = String::new();
    for line in read(&inp.join("requests.tsv"))?.lines() {
        let c: Vec<_> = line.split('\t').collect();
        if c.len() != 32 {
            return Err(format!("request fields {}", c.len()));
        }
        let brief = Brief {
            purpose: purpose(c[6])?,
            technology: tech(c[7])?,
            capacity: num(c[8])?,
            min_unit_area_cm2: num(c[9])?,
            gross_area_budget_cm2: num(c[10])?,
            max_storeys: num(c[11])?,
            max_height_cm: num(c[12])?,
            max_span_cm: num(c[13])?,
            max_sections: num(c[14])?,
            access_width_cm: num(c[15])?,
            lineage: id(c[5])?,
        };
        let footprint = Aabb {
            min: v(num(c[16])?, num(c[23])?, num(c[17])?),
            max: v(
                num(c[18])?,
                num::<i64>(c[24])? + i64::from(brief.max_height_cm) + 100,
                num(c[19])?,
            ),
        };
        let entrance = p3(&c[20..23])?;
        let expected = Design {
            kind: kind(c[25])?,
            floors: num(c[26])?,
            sections: num(c[27])?,
            width_cm: num(c[28])?,
            depth_cm: num(c[29])?,
            capacity: num(c[30])?,
            gross_area_cm2: num(c[31])?,
        };
        let design = design::choose(footprint, entrance, &brief)?;
        if design != expected {
            return Err(format!("actual design changed for {}", c[0]));
        }
        req.insert(
            id(c[0])?,
            Request {
                use_kind: c[1].into(),
                event: id(c[2])?,
                epoch: num(c[3])?,
                parcel: id(c[4])?,
                brief,
                design,
                footprint,
                entrance,
            },
        );
        writeln!(report, "{}\t{:?}", c[0], design).unwrap();
    }
    if req.len() != 66 {
        return Err("66 requests required".into());
    }
    put(&out.join("chooser.tsv"), report)?;
    let mut events = BTreeMap::new();
    for line in read(&inp.join("events.tsv"))?.lines() {
        let c: Vec<_> = line.split('\t').collect();
        events.insert(
            id(c[0])?,
            EventRef {
                subject: id(c[1])?,
                epoch: num(c[2])?,
                construction: c[3] == "1",
            },
        );
    }
    let mut roads = BTreeMap::<u32, Vec<Street>>::new();
    for line in read(&inp.join("roads.tsv"))?.lines() {
        let c: Vec<_> = line.split('\t').collect();
        roads.entry(num(c[0])?).or_default().push(Street {
            id: id(c[1])?,
            points: points(c[2])?,
        });
    }
    let mut lots = BTreeMap::<u32, Vec<Lot>>::new();
    let mut metas = BTreeMap::new();
    for line in read(&inp.join("lots.tsv"))?.lines() {
        let c: Vec<_> = line.split('\t').collect();
        if c.len() != 22 {
            return Err("lot fields".into());
        }
        let q = &req[&id(c[2])?];
        let parcel = id(c[1])?;
        if q.parcel != parcel || q.event != id(c[3])? || q.epoch != num(c[7])? {
            return Err("construction join".into());
        }
        let previous = if c[19] == "-" {
            None
        } else {
            Some(PreviousConstruction {
                source_building: id(c[19])?,
                construction_event: id(c[20])?,
                construction_epoch: num(c[21])?,
            })
        };
        metas.insert(
            parcel,
            Meta {
                previous,
                state_epoch: num(c[8])?,
            },
        );
        lots.entry(num(c[0])?).or_default().push(Lot {
            id: parcel,
            construction: q.event,
            source_building: id(c[2])?,
            state_event: id(c[4])?,
            road: id(c[5])?,
            birth_epoch: num(c[6])?,
            construction_epoch: q.epoch,
            retirement_epoch: None,
            brief: q.brief.clone(),
            program: match q.use_kind.as_str() {
                "heating" => Purpose::Heating,
                "substation" => Purpose::Substation,
                _ => q.brief.purpose,
            },
            design: q.design,
            footprint: q.footprint,
            entrance: q.entrance,
            natural_anchor: p3(&c[11..14])?,
            grade_min_cm: num(c[14])?,
            grade_max_cm: num(c[15])?,
            threshold_y: num(c[16])?,
            approach: points(c[17])?,
            approach_max_y1000_cm: c[18].split(',').map(num).collect::<Result<Vec<_>, _>>()?,
            maintenance: num(c[9])?,
            abandoned: c[10] == "1",
        });
    }
    fs::create_dir(out.join("buildings")).map_err(err)?;
    let mut results = BTreeMap::new();
    for (town, mut ls) in lots {
        let mut streets = roads.remove(&town).ok_or("missing town roads")?;
        if args[2] == "reverse" {
            ls.reverse();
            streets.reverse();
        }
        let ids = ls.iter().map(|l| l.id).collect::<Vec<_>>();
        let d = District::new(ctx.manifest(), 6, ls, streets, &events)?;
        for id in ids {
            let l = d.lot(id).ok_or("active lot")?;
            let q = &req[&l.source_building];
            eprintln!("export {} {}", hex(&id), q.use_kind);
            let b = d
                .building(ctx.manifest(), id)
                .map_err(|e| format!("{}: {e}", hex(&id)))?;
            results.insert(
                id,
                export(&ctx, l, b, q, &metas[&id], inp, out)
                    .map_err(|e| format!("{}: {e}", hex(&id)))?,
            );
        }
    }
    if results.len() != 63 {
        return Err("63 actual buildings required".into());
    }
    let mut index=String::from("parcel\tsource_building\tconstruction\tstate_event\tbuilding_id\tsource_hash\tcomponents\trooms\tportals\tuse\n");
    for s in results.values() {
        index.push_str(s);
    }
    put(&out.join("buildings.tsv"), index)
}
