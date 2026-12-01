use strata_math::{Aabb, Vec3};
use strata_world::fixture::dev_manifest;
use strata_world::records::*;
use strata_world::{ChunkKey, RegionKey};

fn v(x: i64, y: i64, z: i64) -> Vec3 {
    Vec3 { x, y, z }
}
fn b() -> Aabb {
    Aabb {
        min: v(0, 0, 0),
        max: v(100, 100, 100),
    }
}
macro_rules! roundtrip {
    ($t:ty, $value:expr, $m:expr) => {{
        let value = $value;
        let bytes = value.encode($m).unwrap();
        assert_eq!(<$t>::decode(&bytes, $m), Ok(value));
        let mut trailing = bytes.clone();
        trailing.push(0);
        assert_eq!(<$t>::decode(&trailing, $m), Err(RecordError::BadLength));
        assert_eq!(
            <$t>::decode(&bytes, &dev_manifest([99; 32])),
            Err(RecordError::WorldMismatch)
        );
        let mut wrong_schema = bytes.clone();
        wrong_schema[0] = 2;
        assert_eq!(
            <$t>::decode(&wrong_schema, $m),
            Err(RecordError::UnsupportedVersion)
        );
        bytes
    }};
}

#[test]
fn terrain_and_material() {
    let m = dev_manifest([0; 32]);
    let query = TerrainQuery {
        request: TerrainRequest {
            x: -1,
            z: 2,
            epoch: 0,
            layer: 0,
        },
        sample: TerrainSample {
            natural_y: -10,
            surface_y: -10,
            water_y: Some(0),
            slope_permille: 2,
            biome: 2,
            soil: 1,
            resource: 3,
            moisture: 900,
            flood_risk: 1000,
            suitability: 0,
            drainage_to: Some((-2, 2)),
            discharge: 10,
            quality: 0,
        },
    };
    roundtrip!(TerrainQuery, query.clone(), &m);
    let mut invalid = query;
    invalid.sample.surface_y = 0;
    assert_eq!(invalid.encode(&m), Err(RecordError::NonCanonical));

    let tile = TerrainTile {
        chunk: ChunkKey { cx: -1, cz: 0 },
        epoch: 0,
        layer: 0,
        origin: v(-10_000, 0, 0),
        step_cm: 1000,
        heights: (0..121).map(|i| i - 60).collect(),
        material: MaterialId::Concrete,
    };
    let bytes = roundtrip!(TerrainTile, tile.clone(), &m);
    assert_eq!(bytes.len(), 1057);
    assert_eq!(&TerrainTile::indices()[..6], &[0, 11, 1, 1, 11, 12]);
    assert_eq!(TerrainTile::indices().len(), 600);
    let mut bad = bytes.clone();
    bad[83..87].copy_from_slice(&u32::MAX.to_le_bytes());
    assert_eq!(
        TerrainTile::decode(&bad, &m),
        Err(RecordError::ResourceLimit)
    );
    bad = bytes;
    let _ = bad.pop();
    assert!(TerrainTile::decode(&bad, &m).is_err());
    let material = roundtrip!(MaterialId, MaterialId::Paint, &m);
    assert_eq!(material.len(), 36);
    assert_eq!(&material[34..], &[6, 0]);
    assert_eq!(MaterialId::try_from(0), Err(RecordError::UnknownKind));
    assert_ne!(
        visual_seed(&m, [1; 32], 1, 0),
        visual_seed(&m, [1; 32], 2, 0)
    );
}

#[test]
fn history_and_grade() {
    let m = dev_manifest([0; 32]);
    let first = HistoryEvent {
        id: [1; 32],
        epoch: 1,
        stage: 3,
        kind: 1,
        subject: [7; 32],
        anchor: v(1, 0, 1),
        predecessors: vec![],
        cause: 1,
        parcel: None,
        maintenance: 900,
        abandoned: false,
    };
    let mut second = first.clone();
    second.id = [2; 32];
    second.epoch = 2;
    second.predecessors = vec![first.id];
    let mut graph = HistoryGraph {
        region: RegionKey { rx: 0, rz: 0 },
        final_epoch: 2,
        events: vec![first, second],
    };
    roundtrip!(HistoryGraph, graph.clone(), &m);
    graph.events.swap(0, 1);
    assert_eq!(graph.encode(&m), Err(RecordError::NonCanonical));
    graph.events.swap(0, 1);
    graph.events[1].predecessors = vec![[9; 32]];
    assert_eq!(graph.encode(&m), Err(RecordError::MissingDependency));

    let parcel = ParcelPlan {
        id: [1; 32],
        region: RegionKey { rx: 0, rz: 0 },
        birth_epoch: 1,
        history: [2; 32],
        footprint: b(),
        entrance: v(0, 0, 50),
        road: [3; 32],
        typology: 1,
        grade_delta_cm: -10,
        maintenance: 900,
        abandoned: false,
    };
    roundtrip!(ParcelPlan, parcel, &m);
    let mut grade = GradeOverlay {
        parcel: [1; 32],
        min_x: 0,
        min_z: 0,
        max_x: 100,
        max_z: 100,
        epoch: 1,
        delta_cm: -10,
    };
    let bytes = grade.encode_body(&m).unwrap();
    assert_eq!(bytes.len(), 72);
    assert_eq!(GradeOverlay::decode_body(&bytes, &m), Ok(grade.clone()));
    grade.max_x = 0;
    assert_eq!(grade.encode_body(&m), Err(RecordError::OutOfBounds));
}

#[test]
fn geometry_and_pose() {
    let m = dev_manifest([0; 32]);
    let portal = Portal {
        id: [4; 32],
        from: [0; 32],
        to: [3; 32],
        opening: b(),
        kind: 1,
        blocked: false,
        waypoints: vec![v(0, 0, 1)],
    };
    roundtrip!(Portal, portal.clone(), &m);
    let mut plan = BuildingPlan {
        id: [1; 32],
        parcel: [8; 32],
        history: [9; 32],
        origin: v(100, 0, 100),
        bounds: b(),
        typology: 1,
        floors: 1,
        components: vec![Component {
            id: [2; 32],
            role: 1,
            material: MaterialId::Concrete,
            bounds: b(),
        }],
        rooms: vec![Room {
            id: [3; 32],
            bounds: b(),
        }],
        portals: vec![portal],
    };
    roundtrip!(BuildingPlan, plan.clone(), &m);
    let hash = plan.hash(&m).unwrap();
    plan.portals[0].blocked = true;
    assert_ne!(plan.hash(&m).unwrap(), hash);
    plan.portals[0].to = [7; 32];
    assert_eq!(plan.encode(&m), Err(RecordError::MissingDependency));

    let mut batch = MeshBatch {
        chunk: ChunkKey { cx: 0, cz: 0 },
        source_hash: hash,
        origin: v(100, 0, 100),
        lod: 0,
        vertices: [(0, 0), (0, 1), (1, 0)]
            .into_iter()
            .map(|(x, z)| MeshVertex {
                x,
                y: 0,
                z,
                material: MaterialId::Concrete,
            })
            .collect(),
        indices: vec![0, 1, 2],
        spans: vec![MeshSpan {
            first_index: 0,
            count: 3,
            component: [2; 32],
        }],
    };
    roundtrip!(MeshBatch, batch.clone(), &m);
    batch.indices[2] = 3;
    assert_eq!(batch.encode(&m), Err(RecordError::OutOfBounds));

    let mut collider = Collider {
        id: [5; 32],
        component: [2; 32],
        source_hash: hash,
        origin: v(100, 0, 100),
        shape: 0,
        bounds: b(),
        vertices: vec![],
    };
    roundtrip!(Collider, collider.clone(), &m);
    collider.shape = 1;
    assert_eq!(collider.encode(&m), Err(RecordError::UnsupportedShape));

    let pose = PlayerPose {
        author: [1; 32],
        session: [2; 16],
        seq: 3,
        tick: 4,
        feet: v(-5, 6, 7),
        yaw: -8,
        pitch: 9,
        velocity: (-10, 11, -12),
        stance: 1,
        flags: 0,
    };
    let bytes = roundtrip!(PlayerPose, pose.clone(), &m);
    assert_eq!(bytes.len(), 141);
    assert_eq!(&bytes[98..106], &(-5i64).to_le_bytes());
    assert_eq!(&bytes[122..124], &(-8i16).to_le_bytes());
    let mut reserved = bytes;
    reserved[139] = 1;
    assert_eq!(
        PlayerPose::decode(&reserved, &m),
        Err(RecordError::UnknownKind)
    );
}
