//! Experimental one-hop trusted-operator federation, loopback only.
//! No browser credentials leave their home node. No production trust claim.
use super::*;
use std::io::{Error, ErrorKind};
use std::net::SocketAddr;

#[derive(Default)]
pub(super) struct Link {
    pub(super) remote: BTreeMap<String, RemotePeer>,
    key: Option<String>,
    outgoing: VecDeque<(u64, String)>,
}

pub(super) struct RemotePeer {
    pub(super) pos: (i32, i32),
    expires: u64,
}

impl Link {
    pub(super) fn prune(&mut self, now: u64) {
        self.remote.retain(|_, p| p.expires > now);
        self.outgoing.retain(|(t, _)| *t > now);
    }

    pub(super) fn enqueue(&mut self, msg: String, now: u64) -> Reply {
        if self.key.is_none() {
            return err(503);
        }
        if msg.len() + 140 > MAX_BODY {
            return err(413);
        }
        if self.outgoing.iter().any(|(_, s)| s == &msg) {
            return (200, String::new());
        }
        if self.outgoing.len() >= MAX_QUEUE {
            return err(429);
        }
        self.outgoing.push_back((now + LEASE, msg));
        (200, String::new())
    }

    fn import(&mut self, body: &str, now: u64) -> bool {
        let mut next = BTreeMap::new();
        for line in body.lines() {
            let f: Vec<_> = line.split('\t').collect();
            if f.len() != 4 || !hex(f[0], 32) || next.len() >= MAX_PEERS {
                return false;
            }
            let (Ok(x), Ok(z), Ok(ttl)) = (
                f[1].parse::<i32>(),
                f[2].parse::<i32>(),
                f[3].parse::<u64>(),
            ) else {
                return false;
            };
            if !(-LIMIT..=LIMIT).contains(&x)
                || !(-LIMIT..=LIMIT).contains(&z)
                || !(1..=LEASE).contains(&ttl)
            {
                return false;
            }
            if next
                .insert(
                    f[0].to_owned(),
                    RemotePeer {
                        pos: (x, z),
                        expires: now + ttl.min(4),
                    },
                )
                .is_some()
            {
                return false;
            }
        }
        self.remote = next;
        true
    }
}

pub(super) fn handle(node: &mut Node, route: &str, body: &str, now: u64) -> Reply {
    node.prune(now);
    let Some(key) = node.federation.key.as_ref() else {
        return err(403);
    };
    let f: Vec<_> = body.split('\t').collect();
    if f.len() < 3 || f[0] != "a08-federation-v1" || f[1] != node.world || f[2] != key {
        return err(403);
    }
    match route {
        "/federation/leases" if f.len() == 3 => {
            let leases: Vec<_> = node
                .peers
                .iter()
                .map(|(id, p)| format!("{id}\t{}\t{}\t{}", p.pos.0, p.pos.1, p.expires - now))
                .collect();
            (200, leases.join("\n"))
        }
        "/federation/signal" if f.len() == 8 => {
            let (to, from, kind, tx, sdp) = (f[3], f[4], f[5], f[6], f[7]);
            if !hex(to, 32)
                || !hex(from, 32)
                || to == from
                || !hex(tx, 32)
                || !matches!(kind, "offer" | "answer")
                || sdp.is_empty()
                || !sdp
                    .bytes()
                    .all(|c| c.is_ascii_alphanumeric() || matches!(c, b'+' | b'/' | b'='))
            {
                return err(400);
            }
            if !node.federation.remote.contains_key(from) || !node.mutual(from, to) {
                return err(403);
            }
            // Never route an inbound federation frame back out to another node.
            node.enqueue(to, format!("{from}\t{kind}\t{tx}\t{sdp}"), now)
        }
        _ => err(400),
    }
}

fn post(addr: SocketAddr, route: &str, body: &str) -> std::io::Result<String> {
    let bad = || Error::new(ErrorKind::InvalidData, "invalid federation response");
    if body.len() > MAX_BODY {
        return Err(bad());
    }
    let mut s = TcpStream::connect_timeout(&addr, Duration::from_millis(300))?;
    s.set_read_timeout(Some(Duration::from_millis(500)))?;
    s.set_write_timeout(Some(Duration::from_millis(500)))?;
    write!(
        s,
        "POST {route} HTTP/1.1\r\nHost: {addr}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
        body.len()
    )?;
    let deadline = Instant::now() + Duration::from_secs(2);
    let mut response = Vec::new();
    let mut chunk = [0; 4096];
    loop {
        if Instant::now() > deadline {
            return Err(bad());
        }
        let count = s.read(&mut chunk)?;
        if count == 0 {
            break;
        }
        if response.len() + count > MAX_BODY + 8192 {
            return Err(bad());
        }
        response.extend_from_slice(&chunk[..count]);
    }
    let response = std::str::from_utf8(&response).map_err(|_| bad())?;
    let (header, payload) = response.split_once("\r\n\r\n").ok_or_else(bad)?;
    if !header.starts_with("HTTP/1.1 200 ") || payload.len() > MAX_BODY {
        return Err(bad());
    }
    Ok(payload.to_owned())
}

pub(super) fn start(node: &Arc<Mutex<Node>>, start: Instant, port: u16) -> std::io::Result<()> {
    let remote = std::env::var("A08_FEDERATION_PORT").ok();
    let secret = std::env::var("A08_FEDERATION_KEY").ok();
    let (remote, secret) = match (remote, secret) {
        (None, None) => return Ok(()),
        (Some(remote), Some(secret)) if hex(&secret, 64) => (remote, secret),
        _ => {
            return Err(Error::new(
                ErrorKind::InvalidInput,
                "set both A08_FEDERATION_PORT and A08_FEDERATION_KEY (64 hex)",
            ));
        }
    };
    let remote = remote
        .parse::<u16>()
        .ok()
        .filter(|p| *p != 0 && *p != port)
        .ok_or_else(|| Error::new(ErrorKind::InvalidInput, "invalid federation port"))?;
    let addr = SocketAddr::from(([127, 0, 0, 1], remote));
    let prefix = {
        let mut n = node.lock().unwrap();
        n.federation.key = Some(secret.clone());
        format!("a08-federation-v1\t{}\t{secret}", n.world)
    };
    let node = node.clone();
    std::thread::spawn(move || loop {
        let snapshot = post(addr, "/federation/leases", &prefix);
        let outgoing = {
            let mut n = node.lock().unwrap();
            let now = start.elapsed().as_secs();
            n.prune(now);
            if let Ok(body) = snapshot {
                n.federation.import(&body, now);
            }
            n.federation.outgoing.front().cloned()
        };
        if let Some((_, msg)) = outgoing {
            let body = format!("{prefix}\t{msg}");
            if post(addr, "/federation/signal", &body).is_ok() {
                let mut n = node.lock().unwrap();
                if n.federation
                    .outgoing
                    .front()
                    .is_some_and(|(_, s)| s == &msg)
                {
                    n.federation.outgoing.pop_front();
                }
            }
        }
        std::thread::sleep(Duration::from_millis(350));
    });
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bounded_snapshot_rejects_bad_data_and_expires() {
        let id = "11".repeat(16);
        let mut link = Link::default();
        assert!(link.import(&format!("{id}\t-1\t64\t12"), 0));
        assert_eq!(link.remote[&id].pos, (-1, 64));
        assert!(!link.import(&format!("{id}\t0\t0\t13"), 1));
        assert!(!link.import(&format!("{id}\t0\t0\t1\n{id}\t0\t0\t1"), 1));
        assert_eq!(link.remote.len(), 1);
        link.prune(4);
        assert!(link.remote.is_empty());
    }

    #[test]
    fn unauthorized_link_and_queue_cap() {
        let mut n = Node::new("ab".repeat(32));
        assert_eq!(handle(&mut n, "/federation/leases", "", 0).0, 403);
        assert_eq!(n.federation.enqueue("test".into(), 0).0, 503);
        n.federation.key = Some("cd".repeat(32));
        for i in 0..MAX_QUEUE {
            assert_eq!(n.federation.enqueue(i.to_string(), 0).0, 200);
        }
        assert_eq!(n.federation.enqueue("overflow".into(), 0).0, 429);
        n.federation.prune(LEASE);
        assert!(n.federation.outgoing.is_empty());
    }
}
