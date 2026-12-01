//! Experimental native regional event log; not the production wire contract.
use ed25519_dalek::{Signature, Signer, SigningKey, VerifyingKey};
use sha2::{Digest, Sha256};
use std::{
    collections::{BTreeMap, BTreeSet},
    fs::{self, File},
    io::{Read, Write},
    path::Path,
};

pub type Hash = [u8; 32];
pub type Region = [i64; 2];
pub const MAX_PAYLOAD: usize = 1024;
pub const MAX_DEPS: usize = 8;
pub const MAX_FRAME: usize = 1536;
pub const MAX_EVENTS: usize = 4096;
pub const MAX_AUTHOR: usize = 256;
pub const MAX_BATCH: usize = 64;
pub const MAX_SNAPSHOT: usize = 64 + MAX_EVENTS * (2 + MAX_FRAME) + 32;
const MAGIC: &[u8; 4] = b"A09E";
const SNAP: &[u8; 4] = b"A09S";
const VERSION: u8 = 1;

#[derive(Debug)]
pub enum Error {
    Format, Scope, Signature, Limit, Integrity, Io(std::io::Error),
}
impl From<std::io::Error> for Error {
    fn from(e: std::io::Error) -> Self { Self::Io(e) }
}
pub type Result<T> = std::result::Result<T, Error>;

fn hash(b: &[u8]) -> Hash { Sha256::digest(b).into() }

struct Reader<'a>(&'a [u8]);
impl<'a> Reader<'a> {
    fn take(&mut self, n: usize) -> Result<&'a [u8]> {
        if n > self.0.len() { return Err(Error::Format); }
        let (a,b) = self.0.split_at(n); self.0 = b; Ok(a)
    }
    fn arr<const N: usize>(&mut self) -> Result<[u8; N]> {
        self.take(N)?.try_into().map_err(|_| Error::Format)
    }
    fn byte(&mut self) -> Result<u8> { Ok(self.arr::<1>()?[0]) }
    fn u16(&mut self) -> Result<u16> { Ok(u16::from_be_bytes(self.arr()?)) }
    fn u64(&mut self) -> Result<u64> { Ok(u64::from_be_bytes(self.arr()?)) }
    fn i64(&mut self) -> Result<i64> { Ok(i64::from_be_bytes(self.arr()?)) }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub enum Kind { Note = 1, Marker = 2 }
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Op { Put = 1, Delete = 2 }
#[derive(Clone, Debug)]
pub struct Draft {
    pub world: Hash,
    pub region: Region,
    pub counter: u64,
    pub kind: Kind,
    pub op: Op,
    pub object: [u8; 16],
    pub deps: Vec<Hash>,
    pub payload: Vec<u8>,
}
#[derive(Clone, Debug)]
pub struct Event {
    draft: Draft,
    author: Hash,
    id: Hash,
    frame: Vec<u8>,
}
fn text_ok(b: &[u8]) -> bool {
    std::str::from_utf8(b).is_ok_and(|s| s.chars().all(|c| !c.is_control()))
}
fn region_ok(r: Region) -> bool {
    r.iter().all(|v| (-1_000_000..=1_000_000).contains(v))
}
fn validate(d: &Draft) -> Result<()> {
    if !region_ok(d.region) || d.counter == 0 || d.counter > 1_000_000_000 {
        return Err(Error::Format);
    }
    if d.deps.len() > MAX_DEPS || d.payload.len() > MAX_PAYLOAD {
        return Err(Error::Limit);
    }
    if d.deps.windows(2).any(|p| p[0] >= p[1]) { return Err(Error::Format); }
    match (d.kind, d.op) {
        (_, Op::Delete) if d.payload.is_empty() => Ok(()),
        (Kind::Note, Op::Put) if !d.payload.is_empty() && text_ok(&d.payload) => Ok(()),
        (Kind::Marker, Op::Put) if d.payload.len() >= 24 => {
            let mut r = Reader(&d.payload);
            let x = r.i64()?; let y = r.i64()?; let z = r.i64()?;
            if (0..400_000).contains(&x) && (0..400_000).contains(&z)
                && (-10_000_000..=10_000_000).contains(&y) && text_ok(r.0) {
                Ok(())
            } else { Err(Error::Format) }
        }
        _ => Err(Error::Format),
    }
}
fn body(d: &Draft, author: Hash) -> Result<Vec<u8>> {
    validate(d)?;
    let mut b = Vec::new();
    b.extend(MAGIC); b.push(VERSION); b.extend(d.world); b.extend(author);
    for v in d.region { b.extend(v.to_be_bytes()); }
    b.extend(d.counter.to_be_bytes());
    b.push(d.kind as u8); b.push(d.op as u8); b.extend(d.object);
    b.push(d.deps.len() as u8);
    for h in &d.deps { b.extend(h); }
    b.extend((d.payload.len() as u16).to_be_bytes()); b.extend(&d.payload);
    Ok(b)
}
impl Event {
    pub fn sign(d: Draft, key: &SigningKey) -> Result<Self> {
        let mut b = body(&d, key.verifying_key().to_bytes())?;
        let sig = key.sign(&b);
        b.extend(sig.to_bytes());
        Self::decode(&b)
    }
    pub fn decode(frame: &[u8]) -> Result<Self> {
        if frame.len() > MAX_FRAME { return Err(Error::Limit); }
        let mut r = Reader(frame);
        if r.take(4)? != MAGIC || r.byte()? != VERSION { return Err(Error::Format); }
        let world = r.arr()?;
        let author: Hash = r.arr()?;
        let region = [r.i64()?,r.i64()?];
        let counter = r.u64()?;
        let kind = match r.byte()? { 1 => Kind::Note, 2 => Kind::Marker, _ => return Err(Error::Format) };
        let op = match r.byte()? { 1 => Op::Put, 2 => Op::Delete, _ => return Err(Error::Format) };
        let object = r.arr()?;
        let n = r.byte()? as usize;
        if n > MAX_DEPS { return Err(Error::Limit); }
        let mut deps = Vec::with_capacity(n);
        for _ in 0..n { deps.push(r.arr()?); }
        let n = r.u16()? as usize;
        if n > MAX_PAYLOAD { return Err(Error::Limit); }
        let payload = r.take(n)?.to_vec();
        let sig = Signature::from_bytes(&r.arr()?);
        if !r.0.is_empty() { return Err(Error::Format); }
        let draft = Draft { world, region, counter, kind, op, object, deps, payload };
        validate(&draft)?;
        let key = VerifyingKey::from_bytes(&author).map_err(|_| Error::Signature)?;
        key.verify_strict(&frame[..frame.len()-64], &sig).map_err(|_| Error::Signature)?;
        Ok(Self { draft, author, id: hash(frame), frame: frame.to_vec() })
    }
    pub fn id(&self) -> Hash { self.id }
    pub fn bytes(&self) -> &[u8] { &self.frame }
    pub fn author(&self) -> Hash { self.author }
}

pub type ObjectKey = (Hash, Kind, [u8; 16]);
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Value { Live(Vec<u8>), Tombstone }
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Insert { Added, Duplicate }
#[derive(Clone, Debug)]
pub struct Replica {
    world: Hash,
    region: Region,
    events: BTreeMap<Hash, Event>,
    authors: BTreeMap<Hash, usize>,
}
impl Replica {
    pub fn new(world: Hash, region: Region) -> Result<Self> {
        if !region_ok(region) { return Err(Error::Scope); }
        Ok(Self { world, region, events: BTreeMap::new(), authors: BTreeMap::new() })
    }
    pub fn ingest(&mut self, bytes: &[u8]) -> Result<Insert> {
        let e = Event::decode(bytes)?;
        if e.draft.world != self.world || e.draft.region != self.region {
            return Err(Error::Scope);
        }
        if self.events.contains_key(&e.id) { return Ok(Insert::Duplicate); }
        if self.events.len() >= MAX_EVENTS || self.authors.get(&e.author).copied().unwrap_or(0) >= MAX_AUTHOR {
            return Err(Error::Limit);
        }
        *self.authors.entry(e.author).or_default() += 1;
        self.events.insert(e.id, e);
        Ok(Insert::Added)
    }
    // Immutable set union within the capacity envelope. Counter forks retained.
    // Dependencies must resolve to lower-counter events for the same object and author.
    // Permanently unresolved/invalid dependencies remain inert, even after restart.
    pub fn materialize(&self) -> BTreeMap<ObjectKey, Value> {
        let mut ordered: Vec<_> = self.events.values().collect();
        ordered.sort_by_key(|e| (e.draft.counter, e.id));
        let mut ready = BTreeSet::new();
        let mut state = BTreeMap::new();
        for e in ordered {
            let d = &e.draft;
            let k = (e.author, d.kind, d.object);
            if !d.deps.iter().all(|h| ready.contains(h) &&
                self.events.get(h).is_some_and(|p| p.author == e.author
                    && p.draft.kind == d.kind && p.draft.object == d.object
                    && p.draft.counter < d.counter)) { continue; }
            ready.insert(e.id);
            if d.op == Op::Delete { state.insert(k, Value::Tombstone); }
            else if state.get(&k) != Some(&Value::Tombstone) {
                state.insert(k, Value::Live(d.payload.clone()));
            }
        }
        state
    }
    // Bounded sorted summary page. Receiver pages until empty; no full-mesh assumption.
    pub fn summary(&self, after: Option<Hash>) -> Vec<Hash> {
        use std::ops::Bound::{Excluded, Unbounded};
        match after {
            None => self.events.keys().take(MAX_BATCH).copied().collect(),
            Some(h) => self.events.range((Excluded(h), Unbounded)).take(MAX_BATCH).map(|(h,_)| *h).collect(),
        }
    }
    pub fn missing(&self, offered: &[Hash]) -> Result<Vec<Hash>> {
        if offered.len() > MAX_BATCH { return Err(Error::Limit); }
        if offered.windows(2).any(|p| p[0] >= p[1]) { return Err(Error::Format); }
        Ok(offered.iter().filter(|h| !self.events.contains_key(*h)).copied().collect())
    }
    pub fn frames(&self, requested: &[Hash]) -> Result<Vec<Vec<u8>>> {
        if requested.len() > MAX_BATCH { return Err(Error::Limit); }
        if requested.windows(2).any(|p| p[0] >= p[1]) { return Err(Error::Format); }
        Ok(requested.iter().filter_map(|h| self.events.get(h).map(|e| e.frame.clone())).collect())
    }
    pub fn snapshot(&self) -> Vec<u8> {
        let mut b = Vec::new();
        b.extend(SNAP); b.push(VERSION); b.extend(self.world);
        for v in self.region { b.extend(v.to_be_bytes()); }
        b.extend((self.events.len() as u16).to_be_bytes());
        for e in self.events.values() {
            b.extend((e.frame.len() as u16).to_be_bytes()); b.extend(&e.frame);
        }
        let h = hash(&b); b.extend(h); b
    }
    pub fn restore(bytes: &[u8], world: Hash, region: Region) -> Result<Self> {
        if bytes.len() > MAX_SNAPSHOT { return Err(Error::Limit); }
        if bytes.len() < 32 { return Err(Error::Format); }
        let (b, h) = bytes.split_at(bytes.len()-32);
        if hash(b).as_slice() != h { return Err(Error::Integrity); }
        let mut r = Reader(b);
        if r.take(4)? != SNAP || r.byte()? != VERSION { return Err(Error::Format); }
        if r.arr::<32>()? != world || [r.i64()?,r.i64()?] != region { return Err(Error::Scope); }
        let count = r.u16()? as usize;
        if count > MAX_EVENTS { return Err(Error::Limit); }
        let mut out = Self::new(world, region)?;
        let mut prev = None;
        for _ in 0..count {
            let n = r.u16()? as usize;
            if n > MAX_FRAME { return Err(Error::Limit); }
            let frame = r.take(n)?;
            let id = hash(frame);
            if prev.is_some_and(|p| p >= id) { return Err(Error::Format); }
            prev = Some(id);
            if out.ingest(frame)? != Insert::Added { return Err(Error::Format); }
        }
        if !r.0.is_empty() { return Err(Error::Format); }
        Ok(out)
    }
    pub fn content_hash(&self) -> Hash { hash(&self.snapshot()) }
    // Single writer per path, Linux local filesystem. Full log checkpoint, not compaction.
    // A successful return follows file fsync, atomic rename and directory fsync.
    pub fn persist(&self, path: &Path) -> Result<()> {
        let parent = path.parent().filter(|p| !p.as_os_str().is_empty()).unwrap_or(Path::new("."));
        let name = path.file_name().ok_or(Error::Format)?;
        let mut temp = name.to_os_string(); temp.push(".a09-tmp");
        let temp = parent.join(temp);
        let mut f = File::create(&temp)?;
        f.write_all(&self.snapshot())?;
        f.sync_all()?;
        drop(f);
        fs::rename(&temp, path)?;
        File::open(parent)?.sync_all()?;
        Ok(())
    }
    pub fn load(path: &Path, world: Hash, region: Region) -> Result<Self> {
        let mut b = Vec::new();
        File::open(path)?.take((MAX_SNAPSHOT+1) as u64).read_to_end(&mut b)?;
        Self::restore(&b, world, region)
    }
    // Acknowledge only after durability; on IO error caller must reload before retry.
    pub fn durable_ingest(&mut self, path: &Path, bytes: &[u8]) -> Result<Insert> {
        let mut candidate = self.clone();
        let result = candidate.ingest(bytes)?;
        candidate.persist(path)?;
        *self = candidate;
        Ok(result)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    const W: Hash = [42; 32];
    const R: Region = [-1, 2];
    fn key(n:u8) -> SigningKey { SigningKey::from_bytes(&[n;32]) }
    fn event(k:&SigningKey, n:u64, op:Op, s:&str, deps:Vec<Hash>) -> Event {
        Event::sign(Draft {world:W, region:R, counter:n, kind:Kind::Note, op,
            object:[7;16], deps, payload:s.as_bytes().to_vec()},k).unwrap()
    }
    fn replica() -> Replica { Replica::new(W,R).unwrap() }
    fn pull(dst:&mut Replica, src:&Replica) {
        let mut cursor = None;
        loop {
            let page = src.summary(cursor);
            if page.is_empty() { break; }
            cursor = page.last().copied();
            let missing = dst.missing(&page).unwrap();
            for frame in src.frames(&missing).unwrap() { dst.ingest(&frame).unwrap(); }
        }
    }
    #[test]
    fn causal_reorder_and_replay() {
        let k=key(1);
        let a=event(&k,1,Op::Put,"old",vec![]);
        let b=event(&k,2,Op::Put,"new",vec![a.id()]);
        let mut r=replica();
        r.ingest(b.bytes()).unwrap(); assert!(r.materialize().is_empty());
        r.ingest(a.bytes()).unwrap();
        assert_eq!(r.ingest(a.bytes()).unwrap(),Insert::Duplicate);
        assert_eq!(r.materialize().values().next(),Some(&Value::Live(b"new".to_vec())));
    }
    #[test]
    fn permutations_and_partition() {
        let k=key(1); let other=key(2);
        let a=event(&k,1,Op::Put,"one",vec![]);
        let b=event(&k,2,Op::Put,"two",vec![a.id()]);
        let c=event(&k,2,Op::Put,"fork",vec![a.id()]);
        let d=event(&k,3,Op::Delete,"",vec![b.id()]);
        let e=event(&other,1,Op::Put,"independent",vec![]);
        let late=event(&k,4,Op::Put,"no resurrection",vec![]);
        let mut x=replica(); let mut y=replica(); let mut z=replica();
        for v in [&a,&b,&e] { x.ingest(v.bytes()).unwrap(); }
        for v in [&d,&c] { y.ingest(v.bytes()).unwrap(); }
        z.ingest(late.bytes()).unwrap();
        pull(&x,&y); pull(&z,&x); pull(&y,&z); pull(&x,&z);
        assert_eq!(x.content_hash(),y.content_hash()); assert_eq!(x.content_hash(),z.content_hash());
        let target=x.content_hash();
        let events=[a,b,c,d,e,late];
        fn permute(events:&[Event], order:&mut [usize], i:usize, target:Hash) {
            if i==order.len() {
                let mut r=replica();
                for &j in order.iter() { r.ingest(events[j].bytes()).unwrap(); }
                assert_eq!(r.content_hash(),target);
                assert_eq!(r.materialize().values().filter(|v| **v==Value::Tombstone).count(),1);
                assert_eq!(r.materialize().values().filter(|v| matches!(v,Value::Live(_))).count(),1);
                return;
            }
            for j in i..order.len() { order.swap(i,j); permute(events,order,i+1,target); order.swap(i,j); }
        }
        permute(&events,&mut [0,1,2,3,4,5],0,target);
    }
    #[test]
    fn corrupt_frames_and_wrong_scope() {
        let e=event(&key(1),1,Op::Put,"note",vec![]);
        for n in 0..e.bytes().len() { assert!(Event::decode(&e.bytes()[..n]).is_err()); }
        let mut bytes=e.bytes().to_vec(); *bytes.last_mut().unwrap() ^= 1;
        assert!(matches!(Event::decode(&bytes),Err(Error::Signature)));
        let mut r=Replica::new([0;32],R).unwrap();
        assert!(matches!(r.ingest(e.bytes()),Err(Error::Scope)));
        assert!(Event::decode(&vec![0;MAX_FRAME+1]).is_err());
        assert!(replica().missing(&vec![[0;32];MAX_BATCH+1]).is_err());
        let mut spoof=e.bytes().to_vec(); spoof[37..69].copy_from_slice(&key(2).verifying_key().to_bytes());
        assert!(matches!(Event::decode(&spoof),Err(Error::Signature)));
    }
    #[test]
    fn restart_and_corruption() {
        let dir=tempfile::tempdir().unwrap();
        let path=dir.path().join("log");
        let mut r=replica();
        let a=event(&key(1),1,Op::Put,"first",vec![]);
        let b=event(&key(1),2,Op::Delete,"",vec![a.id()]);
        r.durable_ingest(&path,a.bytes()).unwrap();
        r.durable_ingest(&path,b.bytes()).unwrap();
        // Simulate process death before rename by leaving a partial temporary file.
        fs::write(dir.path().join("log.a09-tmp"),b"torn").unwrap();
        let restored=Replica::load(&path,W,R).unwrap();
        assert_eq!(restored.content_hash(),r.content_hash());
        assert_eq!(restored.materialize(),r.materialize());
        let mut bytes=r.snapshot(); bytes[10]^=1;
        assert!(matches!(Replica::restore(&bytes,W,R),Err(Error::Integrity)));
        for n in 0..r.snapshot().len() { assert!(Replica::restore(&r.snapshot()[..n],W,R).is_err()); }
        let backup=dir.path().join("backup"); restored.persist(&backup).unwrap();
        assert_eq!(Replica::load(&backup,W,R).unwrap().content_hash(),r.content_hash());
    }
    #[test]
    fn quotas_and_pagination() {
        let k=key(1); let mut r=replica();
        for n in 1..=MAX_AUTHOR { r.ingest(event(&k,n as u64,Op::Put,"x",vec![]).bytes()).unwrap(); }
        assert!(matches!(r.ingest(event(&k,MAX_AUTHOR as u64+1,Op::Put,"x",vec![]).bytes()),Err(Error::Limit)));
        let mut q=replica(); pull(&mut q,&r);
        assert_eq!(q.content_hash(),r.content_hash());
    }
    #[test]
    fn invalid_dependency_and_marker() {
        let a=event(&key(1),1,Op::Put,"first",vec![]);
        let b=event(&key(2),2,Op::Put,"foreign dependency",vec![a.id()]);
        let mut r=replica(); r.ingest(a.bytes()).unwrap(); r.ingest(b.bytes()).unwrap();
        assert_eq!(r.materialize().len(),1);
        let mut d=Draft{world:W,region:R,counter:1,kind:Kind::Marker,op:Op::Put,object:[2;16],
            deps:vec![],payload:[100i64,20,300].iter().flat_map(|x|x.to_be_bytes()).collect()};
        d.payload.extend(b"station");
        let m=Event::sign(d.clone(),&key(1)).unwrap(); r.ingest(m.bytes()).unwrap();
        assert_eq!(r.materialize().len(),2);
        d.payload[0]=255; assert!(Event::sign(d,&key(1)).is_err());
    }
}
