//! Independent-development golden inputs only, not a city or released world.
use crate::fixture::dev_manifest;
use crate::records::development::*;
use crate::records::{
    BuildingPlan, Collider, Component, MaterialId, MeshBatch, MeshSpan, MeshVertex, Portal, Room,
};
use crate::ChunkKey;
use crate::{ObjectKey, Stage};
use std::fmt::Write as _;
use strata_core::{commitment, hex};
use strata_math::{Aabb, Vec3};

fn v(x: i64, y: i64, z: i64) -> Vec3 {
    Vec3 { x, y, z }
}

pub fn sample() -> (DevelopmentContext, DevelopmentPlan) {
    let source = dev_manifest([0; 32]);
    let context = DevelopmentContext::new(
        &source,
        commitment(b"fixture-city-v1"),
        commitment(b"fixture-grammar-v1"),
    )
    .unwrap();
    let anchor = v(-50, 0, 250);
    let parcel = [11; 32];
    let id = ObjectKey {
        stage: Stage::Building,
        parent: parcel,
        anchor,
        birth_epoch: 5,
        slot: 0,
    }
    .id(context.manifest())
    .unwrap()
    .bytes();
    let plan = DevelopmentPlan {
        plan: BuildingPlan {
            id,
            parcel,
            history: [12; 32],
            origin: v(-100, 0, 200),
            bounds: Aabb {
                min: v(0, -300, 0),
                max: v(600, 4000, 800),
            },
            typology: 0,
            floors: 13,
            components: vec![Component {
                id: [7; 32],
                role: 1,
                material: MaterialId::Concrete,
                bounds: Aabb {
                    min: v(0, 0, 0),
                    max: v(10, 300, 800),
                },
            }],
            rooms: vec![Room {
                id: [8; 32],
                bounds: Aabb {
                    min: v(10, 0, 0),
                    max: v(600, 300, 800),
                },
            }],
            portals: vec![Portal {
                id: [9; 32],
                from: [0; 32],
                to: [8; 32],
                opening: Aabb {
                    min: v(0, 0, 50),
                    max: v(10, 200, 100),
                },
                kind: 1,
                blocked: false,
                waypoints: vec![v(0, 0, 75)],
            }],
        },
        source_building: [13; 32],
        state_event: [14; 32],
        natural_anchor: anchor,
        parcel_birth_epoch: 1,
        construction_epoch: 5,
        state_epoch: 6,
        previous: Some(PreviousConstruction {
            source_building: [15; 32],
            construction_event: [16; 32],
            construction_epoch: 2,
        }),
        brief_hash: commitment(b"fixture-brief-v1"),
        design_lineage: [17; 32],
        technology: Technology::AdvancedFrame,
        sections: 3,
        basements: 2,
        gross_area_cm2: 1_234_567_890,
        programs: vec![
            Program {
                purpose: Purpose::Housing,
                capacity: 123,
            },
            Program {
                purpose: Purpose::Retail,
                capacity: 10,
            },
        ],
    };
    (context, plan)
}

pub fn vector_text() -> String {
    let (context, plan) = sample();
    let mut out = String::new();
    writeln!(&mut out, "context={}", hex(&context.encode())).unwrap();
    writeln!(&mut out, "manifest={}", hex(&context.manifest().encode())).unwrap();
    writeln!(&mut out, "context_id={}", hex(&context.context_id())).unwrap();
    writeln!(&mut out, "plan={}", hex(&plan.encode(&context).unwrap())).unwrap();
    writeln!(
        &mut out,
        "source_hash={}",
        hex(&plan.hash(&context).unwrap())
    )
    .unwrap();
    let (mesh, collider) = geometry(&context, &plan);
    let g = DevelopmentGeometry::new(&context, &plan).unwrap();
    writeln!(&mut out, "mesh={}", hex(&g.encode_mesh(&mesh).unwrap())).unwrap();
    writeln!(&mut out, "mesh_hash={}", hex(&g.mesh_hash(&mesh).unwrap())).unwrap();
    writeln!(
        &mut out,
        "collider={}",
        hex(&g.encode_collider(&collider).unwrap())
    )
    .unwrap();
    writeln!(
        &mut out,
        "collider_hash={}",
        hex(&g.collider_hash(&collider).unwrap())
    )
    .unwrap();
    out
}

pub fn geometry(context: &DevelopmentContext, plan: &DevelopmentPlan) -> (MeshBatch, Collider) {
    let source_hash = plan.hash(context).unwrap();
    let component = &plan.plan.components[0];
    let mesh = MeshBatch {
        chunk: ChunkKey { cx: -1, cz: 0 },
        source_hash,
        origin: plan.plan.origin,
        lod: 0,
        vertices: [(0, 0, 0), (0, 300, 0), (0, 0, 800)]
            .into_iter()
            .map(|(x, y, z)| MeshVertex {
                x,
                y,
                z,
                material: component.material,
            })
            .collect(),
        indices: vec![0, 1, 2],
        spans: vec![MeshSpan {
            first_index: 0,
            count: 3,
            component: component.id,
        }],
    };
    let collider = Collider {
        id: [19; 32],
        component: component.id,
        source_hash,
        origin: plan.plan.origin,
        shape: 0,
        bounds: component.bounds,
        vertices: vec![],
    };
    (mesh, collider)
}
