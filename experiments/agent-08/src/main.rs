use std::{
    collections::{BTreeMap, VecDeque},
    io::{Read, Write},
    net::{TcpListener, TcpStream},
    sync::{
        atomic::{AtomicUsize, Ordering},
        Arc, Mutex,
    },
    time::{Duration, Instant},
};
const MAX_BODY: usize = 32768;
const MAX_PEERS: usize = 128;
const MAX_NEIGHBORS: usize = 8;
const MAX_QUEUE: usize = 16;
const LEASE: u64 = 12;
const WINDOW: u64 = 1;
const RATE: u32 = 12;
const CELL: i32 = 64;
const LIMIT: i32 = 1_000_000;
mod federation;
const PAGE: &str = include_str!("../web/index.html");
const JS: &str = include_str!("../web/client.js");
const E1: &str = include_str!("../web/e1.js");
type Reply = (u16, String);
fn err(code: u16) -> Reply {
    (code, format!("error {code}"))
}
fn hex(s: &str, n: usize) -> bool {
    s.len() == n
        && s.bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}
fn near(a: (i32, i32), b: (i32, i32)) -> bool {
    (a.0.div_euclid(CELL) - b.0.div_euclid(CELL)).abs() <= 1
        && (a.1.div_euclid(CELL) - b.1.div_euclid(CELL)).abs() <= 1
}
struct Peer {
    token: String,
    pos: (i32, i32),
    expires: u64,
    rate_at: u64,
    rate: u32,
    queue: VecDeque<(u64, String)>,
}
struct Node {
    world: String,
    peers: BTreeMap<String, Peer>,
    federation: federation::Link,
}
impl Node {
    fn new(world: String) -> Self {
        Self {
            world,
            peers: BTreeMap::new(),
            federation: federation::Link::default(),
        }
    }
    fn prune(&mut self, now: u64) {
        self.peers.retain(|_, p| p.expires > now);
        self.federation.prune(now);
        for p in self.peers.values_mut() {
            p.queue.retain(|(t, _)| *t > now);
        }
    }
    fn position(&self, id: &str) -> Option<(i32, i32)> {
        self.peers
            .get(id)
            .map(|p| p.pos)
            .or_else(|| self.federation.remote.get(id).map(|p| p.pos))
    }
    fn neighbors(&self, id: &str) -> Vec<String> {
        let Some(pos) = self.position(id) else {
            return Vec::new();
        };
        let local = self.peers.iter().map(|(k, p)| (k, p.pos));
        let remote = self
            .federation
            .remote
            .iter()
            .filter(|(k, _)| !self.peers.contains_key(*k))
            .map(|(k, p)| (k, p.pos));
        let mut v: Vec<_> = local
            .chain(remote)
            .filter(|(k, q)| k.as_str() != id && near(pos, *q))
            .map(|(k, q)| {
                let dx = i64::from(pos.0 - q.0);
                let dz = i64::from(pos.1 - q.1);
                (dx * dx + dz * dz, k.clone())
            })
            .collect();
        v.sort_unstable();
        v.into_iter().take(MAX_NEIGHBORS).map(|(_, k)| k).collect()
    }
    fn mutual(&self, from: &str, to: &str) -> bool {
        self.neighbors(from).iter().any(|k| k == to) && self.neighbors(to).iter().any(|k| k == from)
    }
    fn enqueue(&mut self, to: &str, msg: String, now: u64) -> Reply {
        let Some(peer) = self.peers.get_mut(to) else {
            return err(404);
        };
        let q = &mut peer.queue;
        if q.iter().any(|(_, s)| s == &msg) {
            return (200, String::new());
        }
        if q.len() >= MAX_QUEUE {
            return err(429);
        }
        q.push_back((now + LEASE, msg));
        (200, String::new())
    }
    fn handle(&mut self, route: &str, body: &str, now: u64) -> Reply {
        self.prune(now);
        if body.len() > MAX_BODY {
            return err(413);
        }
        let f: Vec<_> = body.split('\t').collect();
        if f.len() < 4 || f[0] != "a08-v1" || f[1] != self.world || !hex(f[2], 32) || !hex(f[3], 64)
        {
            return err(400);
        }
        let (id, token) = (f[2], f[3]);
        if route == "/lease" {
            if f.len() != 6 {
                return err(400);
            }
            let (Ok(x), Ok(z)) = (f[4].parse::<i32>(), f[5].parse::<i32>()) else {
                return err(400);
            };
            if !(-LIMIT..=LIMIT).contains(&x) || !(-LIMIT..=LIMIT).contains(&z) {
                return err(400);
            }
            if !self.peers.contains_key(id) {
                if self.peers.len() >= MAX_PEERS {
                    return err(503);
                }
                self.peers.insert(
                    id.into(),
                    Peer {
                        token: token.into(),
                        pos: (x, z),
                        expires: now + LEASE,
                        rate_at: now,
                        rate: 0,
                        queue: VecDeque::new(),
                    },
                );
            }
            if self.peers[id].token != token {
                return err(403);
            }
        }
        let Some(p) = self.peers.get_mut(id) else {
            return err(404);
        };
        if p.token != token {
            return err(403);
        }
        if now >= p.rate_at + WINDOW {
            p.rate_at = now;
            p.rate = 0;
        }
        if p.rate >= RATE {
            return err(429);
        }
        p.rate += 1;
        match route {
            "/lease" => {
                p.pos = (f[4].parse().unwrap(), f[5].parse().unwrap());
                p.expires = now + LEASE;
                (
                    200,
                    self.neighbors(id)
                        .into_iter()
                        .filter(|other| self.neighbors(other).iter().any(|k| k == id))
                        .collect::<Vec<_>>()
                        .join("\n"),
                )
            }
            "/poll" if f.len() == 4 => {
                // Return one envelope per poll, bounding the response as well as storage.
                (200, p.queue.pop_front().map(|(_, s)| s).unwrap_or_default())
            }
            "/signal" if f.len() == 8 => {
                let (to, kind, tx, sdp) = (f[4], f[5], f[6], f[7]);
                if !hex(to, 32)
                    || to == id
                    || !hex(tx, 32)
                    || !matches!(kind, "offer" | "answer")
                    || sdp.is_empty()
                    || !sdp
                        .bytes()
                        .all(|c| c.is_ascii_alphanumeric() || matches!(c, b'+' | b'/' | b'='))
                {
                    return err(400);
                }
                if !self.mutual(id, to) {
                    return err(403);
                }
                let msg = format!("{id}\t{kind}\t{tx}\t{sdp}");
                if self.peers.contains_key(to) {
                    self.enqueue(to, msg, now)
                } else {
                    self.federation.enqueue(format!("{to}\t{msg}"), now)
                }
            }
            _ => err(400),
        }
    }
}
fn read_request(s: &mut TcpStream) -> std::io::Result<(String, String, String)> {
    use std::io::{Error, ErrorKind};
    let bad = || Error::new(ErrorKind::InvalidData, "invalid request");
    let deadline = Instant::now() + Duration::from_secs(3);
    s.set_read_timeout(Some(Duration::from_millis(500)))?;
    let mut h = Vec::new();
    let mut b = [0u8; 1];
    while !h.ends_with(b"\r\n\r\n") {
        if h.len() >= 8192 || Instant::now() > deadline {
            return Err(bad());
        }
        s.read_exact(&mut b)?;
        h.push(b[0]);
    }
    let h = std::str::from_utf8(&h).map_err(|_| bad())?;
    let mut lines = h.split("\r\n");
    let first = lines.next().ok_or_else(bad)?;
    let fields: Vec<_> = first.split(' ').collect();
    if fields.len() != 3 || fields[2] != "HTTP/1.1" {
        return Err(bad());
    }
    let mut len = None;
    let mut origin = String::new();
    for line in lines.filter(|x| !x.is_empty()) {
        let (k, v) = line.split_once(':').ok_or_else(bad)?;
        if k.eq_ignore_ascii_case("transfer-encoding") {
            return Err(bad());
        }
        if k.eq_ignore_ascii_case("content-length") {
            if len.is_some() {
                return Err(bad());
            }
            len = Some(v.trim().parse::<usize>().map_err(|_| bad())?);
        }
        if k.eq_ignore_ascii_case("origin") {
            origin = v.trim().to_owned();
        }
    }
    let n = len.unwrap_or(0);
    if n > MAX_BODY {
        return Err(bad());
    }
    let mut body = vec![0; n];
    let mut offset = 0;
    while offset < n {
        if Instant::now() > deadline {
            return Err(bad());
        }
        let k = s.read(&mut body[offset..])?;
        if k == 0 {
            return Err(bad());
        }
        offset += k;
    }
    Ok((
        format!("{} {}", fields[0], fields[1]),
        String::from_utf8(body).map_err(|_| bad())?,
        origin,
    ))
}
fn allowed_origin(o: &str) -> bool {
    o.is_empty()
        || ["http://127.0.0.1:", "http://localhost:"]
            .iter()
            .any(|p| o.strip_prefix(*p).is_some_and(|s| s.parse::<u16>().is_ok()))
}
fn serve(mut s: TcpStream, node: &Mutex<Node>, start: Instant) {
    let _ = s.set_write_timeout(Some(Duration::from_secs(2)));
    let (code, body, origin, typ) = match read_request(&mut s) {
        Ok((route, body, o)) if allowed_origin(&o) => {
            let (code, b, t) = match route.as_str() {
                "GET /" => (200, PAGE.to_owned(), "text/html; charset=utf-8"),
                "GET /client.js" => (200, JS.to_owned(), "text/javascript; charset=utf-8"),
                "GET /e1.js" => (200, E1.to_owned(), "text/javascript; charset=utf-8"),
                "GET /health" => (200, "ok".into(), "text/plain"),
                "OPTIONS /lease" | "OPTIONS /poll" | "OPTIONS /signal" => {
                    (204, String::new(), "text/plain")
                }
                "POST /federation/leases" | "POST /federation/signal" if o.is_empty() => {
                    let (c, b) = federation::handle(
                        &mut node.lock().unwrap(),
                        &route[5..],
                        &body,
                        start.elapsed().as_secs(),
                    );
                    (c, b, "text/plain")
                }
                "POST /lease" | "POST /poll" | "POST /signal" => {
                    let (c, b) =
                        node.lock()
                            .unwrap()
                            .handle(&route[5..], &body, start.elapsed().as_secs());
                    (c, b, "text/plain")
                }
                _ => (404, String::new(), "text/plain"),
            };
            (code, b, o, t)
        }
        _ => (400, String::new(), String::new(), "text/plain"),
    };
    let cors = if origin.is_empty() {
        String::new()
    } else {
        format!("Access-Control-Allow-Origin: {origin}\r\nVary: Origin\r\nAccess-Control-Allow-Methods: POST, OPTIONS\r\nAccess-Control-Allow-Headers: Content-Type\r\n")
    };
    let reason = match code {
        200 => "OK",
        204 => "No Content",
        400 => "Bad Request",
        403 => "Forbidden",
        404 => "Not Found",
        413 => "Payload Too Large",
        429 => "Too Many Requests",
        503 => "Service Unavailable",
        _ => "Error",
    };
    let _=write!(s,"HTTP/1.1 {code} {reason}\r\nContent-Type: {typ}\r\nContent-Length: {}\r\nConnection: close\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\n{cors}\r\n{body}",body.len());
}
fn main() -> std::io::Result<()> {
    let args: Vec<_> = std::env::args().collect();
    assert!(
        args.len() == 3 && hex(&args[2], 64),
        "usage: strata-a08-spike PORT WORLD_HEX64"
    );
    let port = args[1].parse::<u16>().expect("port");
    let listener = TcpListener::bind(("127.0.0.1", port))?;
    let node = Arc::new(Mutex::new(Node::new(args[2].clone())));
    let active = Arc::new(AtomicUsize::new(0));
    let start = Instant::now();
    federation::start(&node, start, port)?;
    eprintln!("A08 listening on {}", listener.local_addr()?);
    for stream in listener.incoming().flatten() {
        if active.fetch_add(1, Ordering::AcqRel) >= 16 {
            active.fetch_sub(1, Ordering::AcqRel);
            continue;
        }
        let (n, a) = (node.clone(), active.clone());
        std::thread::spawn(move || {
            struct Guard(Arc<AtomicUsize>);
            impl Drop for Guard {
                fn drop(&mut self) {
                    self.0.fetch_sub(1, Ordering::AcqRel);
                }
            }
            let _g = Guard(a);
            serve(stream, &n, start);
        });
    }
    Ok(())
}
#[cfg(test)]
mod tests {
    use super::*;
    fn world() -> String {
        "ab".repeat(32)
    }
    fn id(n: u32) -> String {
        format!("{n:032x}")
    }
    fn req(n: u32, tail: &str) -> String {
        format!(
            "a08-v1\t{}\t{}\t{}{}",
            world(),
            id(n),
            "cd".repeat(32),
            tail
        )
    }
    fn add(n: &mut Node, i: u32, x: i32, z: i32, t: u64) -> Reply {
        n.handle("/lease", &req(i, &format!("\t{x}\t{z}")), t)
    }
    #[test]
    fn lease_and_expiry() {
        let mut n = Node::new(world());
        assert_eq!(add(&mut n, 1, 0, 0, 0).0, 200);
        assert_eq!(add(&mut n, 2, 1, 1, 1).1, id(1));
        assert_eq!(add(&mut n, 2, 1, 1, 12).1, "");
    }
    #[test]
    fn negative_cells() {
        assert!(near((-1, 0), (0, 0)));
        assert!(!near((-65, 0), (0, 0)));
        for x in -200..200 {
            for z in -3..3 {
                assert_eq!(near((x, z), (0, 0)), near((0, 0), (x, z)));
            }
        }
    }
    #[test]
    fn signaling_and_auth() {
        let mut n = Node::new(world());
        add(&mut n, 1, 0, 0, 0);
        add(&mut n, 2, 1, 1, 0);
        let msg = req(1, &format!("\t{}\toffer\t{}\tYWJj", id(2), id(99)));
        assert_eq!(n.handle("/signal", &msg, 1).0, 200);
        assert_eq!(n.handle("/signal", &msg, 1).0, 200);
        assert_eq!(
            n.handle("/poll", &req(2, ""), 1).1,
            format!("{}\toffer\t{}\tYWJj", id(1), id(99))
        );
        assert_eq!(n.handle("/poll", &req(2, ""), 1).1, "");
        assert_eq!(
            n.handle(
                "/poll",
                &req(2, "").replace(&"cd".repeat(32), &"ef".repeat(32)),
                1
            )
            .0,
            403
        );
    }
    #[test]
    fn caps_and_invalid() {
        let mut n = Node::new(world());
        for i in 1..=MAX_PEERS as u32 {
            assert_eq!(add(&mut n, i, 0, 0, 0).0, 200);
        }
        assert_eq!(add(&mut n, 999, 0, 0, 0).0, 503);
        assert_eq!(n.neighbors(&id(1)).len(), MAX_NEIGHBORS);
        assert_eq!(add(&mut n, 1, i32::MAX, 0, 0).0, 400);
        assert_eq!(
            n.handle("/lease", &req(1, "\t0\t0").replace("a08-v1", "a08-v2"), 0)
                .0,
            400
        );
        assert_eq!(n.handle("/poll", &"x".repeat(MAX_BODY + 1), 0).0, 413);
        for _ in 1..RATE {
            assert_eq!(n.handle("/poll", &req(1, ""), 0).0, 200);
        }
        assert_eq!(n.handle("/poll", &req(1, ""), 0).0, 429);
    }
    #[test]
    fn queue_cap_and_world() {
        let mut n = Node::new(world());
        add(&mut n, 1, 0, 0, 0);
        add(&mut n, 2, 1, 1, 0);
        let wrong = req(1, "").replace(&world(), &"ef".repeat(32));
        assert_eq!(n.handle("/poll", &wrong, 0).0, 400);
        for i in 0..MAX_QUEUE {
            let msg = req(
                1,
                &format!("\t{}\toffer\t{}\tYWJj", id(2), id(100 + i as u32)),
            );
            assert_eq!(n.handle("/signal", &msg, 1 + i as u64 / 8).0, 200);
        }
        let msg = req(1, &format!("\t{}\toffer\t{}\tYWJj", id(2), id(999)));
        assert_eq!(n.handle("/signal", &msg, 3).0, 429);
        assert_eq!(n.peers[&id(2)].queue.len(), MAX_QUEUE);
        assert_eq!(
            n.handle("/signal", &msg.replace("YWJj", "not!base64"), 3).0,
            400
        );
    }
    #[test]
    fn handover() {
        let mut n = Node::new(world());
        add(&mut n, 1, 0, 0, 0);
        add(&mut n, 2, 1, 1, 0);
        assert_eq!(add(&mut n, 1, 200, 0, 1).1, "");
        assert_eq!(
            n.handle(
                "/signal",
                &req(1, &format!("\t{}\toffer\t{}\tYWJj", id(2), id(99))),
                2
            )
            .0,
            403
        );
    }
}
