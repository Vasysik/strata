//! Development-only type-4 schema 2. Never valid as a C1 schema-1 record.
//! Geometry is the existing BuildingPlan body; no second geometry generator.
use super::*;
use crate::{ObjectKey, Stage};
use strata_core::{commitment, Genesis, MANIFEST_LEN};

pub const NAMESPACE: [u8; 16] = *b"STRATA-CITY-DEV1";
pub const CONTEXT_LEN: usize = 8 + MANIFEST_LEN + 64;
const MAGIC: &[u8; 8] = b"STRDEV01";
pub const SCHEMA: u16 = 2;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct DevelopmentContext {
    source: Manifest,
    city: Hash,
    grammar: Hash,
    manifest: Manifest,
}

impl DevelopmentContext {
    /// Source must be independently verified by the caller. City and grammar
    /// commitments are raw SHA-256 of exact reviewed development input bytes.
    pub fn new(source: &Manifest, city: Hash, grammar: Hash) -> Result<Self> {
        require(
            source.genesis().namespace != NAMESPACE,
            RecordError::WorldMismatch,
        )?;
        id(&city)?;
        id(&grammar)?;
        let mut descriptor = Vec::with_capacity(CONTEXT_LEN);
        descriptor.extend_from_slice(MAGIC);
        descriptor.extend_from_slice(&source.encode());
        descriptor.extend_from_slice(&city);
        descriptor.extend_from_slice(&grammar);
        let g = source.genesis();
        let manifest = Manifest::new(Genesis {
            namespace: NAMESPACE,
            seed: g.seed,
            generator: commitment(&descriptor),
            parameters: g.parameters,
            l: g.l,
            v: g.v,
            final_epoch: g.final_epoch,
            revision: 1,
        })
        .map_err(|_| RecordError::NonCanonical)?;
        Ok(Self {
            source: source.clone(),
            city,
            grammar,
            manifest,
        })
    }

    pub fn decode(bytes: &[u8]) -> Result<Self> {
        require(bytes.len() == CONTEXT_LEN, RecordError::BadLength)?;
        let mut r = Reader { rest: bytes };
        require(&r.take::<8>()? == MAGIC, RecordError::UnsupportedVersion)?;
        let source =
            Manifest::decode(&r.take::<MANIFEST_LEN>()?).map_err(|_| RecordError::NonCanonical)?;
        Self::new(&source, r.take()?, r.take()?)
    }

    pub fn encode(&self) -> Vec<u8> {
        let mut bytes = Vec::with_capacity(CONTEXT_LEN);
        bytes.extend_from_slice(MAGIC);
        bytes.extend_from_slice(&self.source.encode());
        bytes.extend_from_slice(&self.city);
        bytes.extend_from_slice(&self.grammar);
        bytes
    }

    /// Development identity for ObjectKey only, not an approved world genesis.
    pub fn manifest(&self) -> &Manifest {
        &self.manifest
    }

    pub fn context_id(&self) -> Hash {
        self.manifest.world_id().bytes()
    }

    pub fn source_world(&self) -> Hash {
        self.source.world_id().bytes()
    }

    pub fn city_digest(&self) -> Hash {
        self.city
    }

    pub fn grammar_digest(&self) -> Hash {
        self.grammar
    }

    pub fn verify_inputs(&self, city: &[u8], grammar: &[u8]) -> Result<()> {
        require(
            commitment(city) == self.city && commitment(grammar) == self.grammar,
            RecordError::MissingDependency,
        )
    }
}

/// A functional program, not a whole-building prefab.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
#[repr(u16)]
pub enum Purpose {
    Housing = 1,
    Civic = 2,
    School = 3,
    Clinic = 4,
    Retail = 5,
    Workshop = 6,
    Warehouse = 7,
    Heating = 8,
    Substation = 9,
}

impl TryFrom<u16> for Purpose {
    type Error = RecordError;
    fn try_from(value: u16) -> Result<Self> {
        match value {
            1 => Ok(Self::Housing),
            2 => Ok(Self::Civic),
            3 => Ok(Self::School),
            4 => Ok(Self::Clinic),
            5 => Ok(Self::Retail),
            6 => Ok(Self::Workshop),
            7 => Ok(Self::Warehouse),
            8 => Ok(Self::Heating),
            9 => Ok(Self::Substation),
            _ => Err(RecordError::UnknownKind),
        }
    }
}

/// Technology/structural family, independent of purpose and storey count.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
#[repr(u16)]
pub enum Technology {
    LowRise = 1,
    Panel = 2,
    Frame = 3,
    AdvancedFrame = 4,
}

impl TryFrom<u16> for Technology {
    type Error = RecordError;
    fn try_from(value: u16) -> Result<Self> {
        match value {
            1 => Ok(Self::LowRise),
            2 => Ok(Self::Panel),
            3 => Ok(Self::Frame),
            4 => Ok(Self::AdvancedFrame),
            _ => Err(RecordError::UnknownKind),
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Program {
    pub purpose: Purpose,
    /// Producer-defined units: households for housing, other service/job
    /// capacity as documented in the exact causal brief.
    pub capacity: u32,
}

impl Wire for Program {
    const MIN: usize = 6;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        (self.purpose as u16).put(out)?;
        self.capacity.put(out)
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            purpose: Purpose::try_from(u16::get(r)?)?,
            capacity: u32::get(r)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PreviousConstruction {
    pub source_building: Hash,
    pub construction_event: Hash,
    pub construction_epoch: u32,
}

impl Wire for PreviousConstruction {
    const MIN: usize = 68;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.source_building.put(out)?;
        self.construction_event.put(out)?;
        self.construction_epoch.put(out)
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            source_building: Hash::get(r)?,
            construction_event: Hash::get(r)?,
            construction_epoch: u32::get(r)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct DevelopmentPlan {
    /// Parcel and history are exact source DTO parcel/construction-event IDs
    /// in this context, not claims that those IDs are canonical C1 records.
    /// The plan ID is a development ObjectKey with source parcel parent.
    pub plan: BuildingPlan,
    pub source_building: Hash,
    pub state_event: Hash,
    pub natural_anchor: Vec3,
    pub parcel_birth_epoch: u32,
    pub construction_epoch: u32,
    pub state_epoch: u32,
    pub previous: Option<PreviousConstruction>,
    pub brief_hash: Hash,
    pub design_lineage: Hash,
    pub technology: Technology,
    pub sections: u16,
    pub basements: u16,
    pub gross_area_cm2: u64,
    pub programs: Vec<Program>,
}

impl DevelopmentPlan {
    pub const TYPE: u16 = 4;

    fn check(&self, context: &DevelopmentContext) -> Result<()> {
        let m = context.manifest();
        // 0 = unclassified parametric, 1..6 = optional initial classifications.
        // Floors, dimensions and programs are independent of these labels.
        self.plan.check_geometry(m, self.plan.typology <= 6)?;
        require(
            !self.plan.components.is_empty(),
            RecordError::MissingDependency,
        )?;
        for hash in [
            &self.source_building,
            &self.state_event,
            &self.brief_hash,
            &self.design_lineage,
        ] {
            id(hash)?;
        }
        require(self.source_building != self.plan.id, RecordError::InvalidId)?;
        global(self.natural_anchor, m)?;
        require(
            self.parcel_birth_epoch <= self.construction_epoch
                && self.construction_epoch <= self.state_epoch
                && self.state_epoch <= m.genesis().final_epoch,
            RecordError::OutOfBounds,
        )?;
        require(
            self.state_event != self.plan.history || self.state_epoch == self.construction_epoch,
            RecordError::NonCanonical,
        )?;
        let expected = ObjectKey {
            stage: Stage::Building,
            parent: self.plan.parcel,
            anchor: self.natural_anchor,
            birth_epoch: self.construction_epoch,
            slot: 0,
        }
        .id(m)
        .map_err(|_| RecordError::InvalidId)?
        .bytes();
        require(expected == self.plan.id, RecordError::InvalidId)?;
        if let Some(p) = &self.previous {
            id(&p.source_building)?;
            id(&p.construction_event)?;
            require(
                p.source_building != self.source_building
                    && p.construction_event != self.plan.history
                    && self.parcel_birth_epoch <= p.construction_epoch
                    && p.construction_epoch < self.construction_epoch,
                RecordError::NonCanonical,
            )?;
        }
        require(
            (1..=256).contains(&self.sections)
                && self.basements <= 256
                && self.gross_area_cm2 > 0
                && !self.programs.is_empty()
                && self.programs.len() <= 9,
            RecordError::OutOfBounds,
        )?;
        sorted(self.programs.iter().map(|p| p.purpose))?;
        require(
            self.programs.iter().all(|p| p.capacity > 0),
            RecordError::OutOfBounds,
        )
    }

    pub fn verify_brief(&self, bytes: &[u8]) -> Result<()> {
        require(
            commitment(bytes) == self.brief_hash,
            RecordError::MissingDependency,
        )
    }

    pub fn encode(&self, context: &DevelopmentContext) -> Result<Vec<u8>> {
        self.check(context)?;
        let mut out = Vec::new();
        SCHEMA.put(&mut out)?;
        context.context_id().put(&mut out)?;
        self.plan.put(&mut out)?;
        self.source_building.put(&mut out)?;
        self.state_event.put(&mut out)?;
        self.natural_anchor.put(&mut out)?;
        self.parcel_birth_epoch.put(&mut out)?;
        self.construction_epoch.put(&mut out)?;
        self.state_epoch.put(&mut out)?;
        self.previous.put(&mut out)?;
        self.brief_hash.put(&mut out)?;
        self.design_lineage.put(&mut out)?;
        (self.technology as u16).put(&mut out)?;
        self.sections.put(&mut out)?;
        self.basements.put(&mut out)?;
        self.gross_area_cm2.put(&mut out)?;
        put_vec(&self.programs, 9, &mut out)?;
        require(out.len() <= MAX_RECORD_BYTES, RecordError::ResourceLimit)?;
        Ok(out)
    }

    pub fn decode(bytes: &[u8], context: &DevelopmentContext) -> Result<Self> {
        require(bytes.len() <= MAX_RECORD_BYTES, RecordError::ResourceLimit)?;
        let mut r = Reader { rest: bytes };
        require(u16::get(&mut r)? == SCHEMA, RecordError::UnsupportedVersion)?;
        require(
            Hash::get(&mut r)? == context.context_id(),
            RecordError::WorldMismatch,
        )?;
        let value = Self {
            plan: BuildingPlan::get(&mut r)?,
            source_building: Hash::get(&mut r)?,
            state_event: Hash::get(&mut r)?,
            natural_anchor: Vec3::get(&mut r)?,
            parcel_birth_epoch: u32::get(&mut r)?,
            construction_epoch: u32::get(&mut r)?,
            state_epoch: u32::get(&mut r)?,
            previous: Option::<PreviousConstruction>::get(&mut r)?,
            brief_hash: Hash::get(&mut r)?,
            design_lineage: Hash::get(&mut r)?,
            technology: Technology::try_from(u16::get(&mut r)?)?,
            sections: u16::get(&mut r)?,
            basements: u16::get(&mut r)?,
            gross_area_cm2: u64::get(&mut r)?,
            programs: get_vec(&mut r, 9)?,
        };
        require(r.rest.is_empty(), RecordError::BadLength)?;
        value.check(context)?;
        Ok(value)
    }

    /// Development-only source digest. Never a C1 record hash.
    pub fn hash(&self, context: &DevelopmentContext) -> Result<Hash> {
        let bytes = self.encode(context)?;
        Ok(dev_hash(Self::TYPE, &bytes))
    }
}

/// Verified source-bound geometry for one development plan. The exact plan
/// digest is computed once, never supplied by a mesh/collider producer.
pub struct DevelopmentGeometry<'a> {
    context: &'a DevelopmentContext,
    plan: &'a DevelopmentPlan,
    source_hash: Hash,
}

impl<'a> DevelopmentGeometry<'a> {
    pub fn new(context: &'a DevelopmentContext, plan: &'a DevelopmentPlan) -> Result<Self> {
        Ok(Self {
            context,
            plan,
            source_hash: plan.hash(context)?,
        })
    }

    pub fn source_hash(&self) -> Hash {
        self.source_hash
    }

    fn component(&self, hash: Hash) -> Result<&Component> {
        let c = &self.plan.plan.components;
        let index = c
            .binary_search_by_key(&hash, |v| v.id)
            .map_err(|_| RecordError::MissingDependency)?;
        Ok(&c[index])
    }

    fn check_mesh(&self, mesh: &MeshBatch) -> Result<()> {
        let m = self.context.manifest();
        mesh.check(m)?;
        require(
            mesh.source_hash == self.source_hash,
            RecordError::MissingDependency,
        )?;
        for span in &mesh.spans {
            let component = self.component(span.component)?;
            let lo = self
                .plan
                .plan
                .origin
                .translate(component.bounds.min, m)
                .map_err(|_| RecordError::OutOfBounds)?;
            let hi = self
                .plan
                .plan
                .origin
                .translate(component.bounds.max, m)
                .map_err(|_| RecordError::OutOfBounds)?;
            for &index in
                &mesh.indices[span.first_index as usize..(span.first_index + span.count) as usize]
            {
                let v = &mesh.vertices[index as usize];
                let p = mesh
                    .origin
                    .translate(
                        Vec3 {
                            x: i64::from(v.x),
                            y: i64::from(v.y),
                            z: i64::from(v.z),
                        },
                        m,
                    )
                    .map_err(|_| RecordError::OutOfBounds)?;
                require(
                    v.material == component.material
                        && (lo.x..=hi.x).contains(&p.x)
                        && (lo.y..=hi.y).contains(&p.y)
                        && (lo.z..=hi.z).contains(&p.z),
                    RecordError::OutOfBounds,
                )?;
            }
        }
        Ok(())
    }

    fn check_collider(&self, collider: &Collider) -> Result<()> {
        let m = self.context.manifest();
        collider.check(m)?;
        require(
            collider.source_hash == self.source_hash,
            RecordError::MissingDependency,
        )?;
        let component = self.component(collider.component)?;
        let global_bounds = |b: Aabb, origin: Vec3| -> Result<Aabb> {
            Ok(Aabb {
                min: origin
                    .translate(b.min, m)
                    .map_err(|_| RecordError::OutOfBounds)?,
                max: origin
                    .translate(b.max, m)
                    .map_err(|_| RecordError::OutOfBounds)?,
            })
        };
        require(
            global_bounds(collider.bounds, collider.origin)?
                == global_bounds(component.bounds, self.plan.plan.origin)?,
            RecordError::OutOfBounds,
        )
    }

    fn encode_body<T: Wire>(&self, record: &T) -> Result<Vec<u8>> {
        let mut bytes = Vec::new();
        SCHEMA.put(&mut bytes)?;
        self.context.context_id().put(&mut bytes)?;
        record.put(&mut bytes)?;
        require(bytes.len() <= MAX_RECORD_BYTES, RecordError::ResourceLimit)?;
        Ok(bytes)
    }

    fn decode_body<T: Wire>(&self, bytes: &[u8]) -> Result<T> {
        require(bytes.len() <= MAX_RECORD_BYTES, RecordError::ResourceLimit)?;
        let mut r = Reader { rest: bytes };
        require(u16::get(&mut r)? == SCHEMA, RecordError::UnsupportedVersion)?;
        require(
            Hash::get(&mut r)? == self.context.context_id(),
            RecordError::WorldMismatch,
        )?;
        let value = T::get(&mut r)?;
        require(r.rest.is_empty(), RecordError::BadLength)?;
        Ok(value)
    }

    pub fn encode_mesh(&self, mesh: &MeshBatch) -> Result<Vec<u8>> {
        self.check_mesh(mesh)?;
        self.encode_body(mesh)
    }

    pub fn decode_mesh(&self, bytes: &[u8]) -> Result<MeshBatch> {
        let mesh = self.decode_body(bytes)?;
        self.check_mesh(&mesh)?;
        Ok(mesh)
    }

    pub fn mesh_hash(&self, mesh: &MeshBatch) -> Result<Hash> {
        Ok(dev_hash(MeshBatch::TYPE, &self.encode_mesh(mesh)?))
    }

    pub fn encode_collider(&self, collider: &Collider) -> Result<Vec<u8>> {
        self.check_collider(collider)?;
        self.encode_body(collider)
    }

    pub fn decode_collider(&self, bytes: &[u8]) -> Result<Collider> {
        let collider = self.decode_body(bytes)?;
        self.check_collider(&collider)?;
        Ok(collider)
    }

    pub fn collider_hash(&self, collider: &Collider) -> Result<Hash> {
        Ok(dev_hash(Collider::TYPE, &self.encode_collider(collider)?))
    }
}

fn dev_hash(tag: u16, bytes: &[u8]) -> Hash {
    let mut tagged = Vec::with_capacity(2 + bytes.len());
    tagged.extend_from_slice(&tag.to_le_bytes());
    tagged.extend_from_slice(bytes);
    domain_hash(b"STRATA/record/DEV-CITY-v1", &tagged)
}
