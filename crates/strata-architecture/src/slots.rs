//! A05 numeric semantic slot registry, proposed to A00. No discovery-order IDs.
use strata_world::Stage;

fn number(value: &str, max: u64) -> Result<u64, &'static str> {
    let n: u64 = value.parse().map_err(|_| "invalid numeric slot")?;
    if n > max {
        return Err("slot range");
    }
    Ok(n)
}

// 8 bits section, 8 floor, 8 side, 8 role, 16 subslot a, 16 subslot b.
// Section index +1, floor ordinal +2; zero means absent.
fn label_slot(label: &str) -> Result<u64, &'static str> {
    label_slot_limit(label, 9)
}

fn label_slot_limit(label: &str, max_floor: i32) -> Result<u64, &'static str> {
    let parts: Vec<_> = label.split('/').collect();
    let mut section = 0;
    let mut floor = 0;
    let mut side = 0;
    let mut tail = &parts[1..];
    if tail.first() == Some(&"section") {
        section = number(tail.get(1).ok_or("missing section")?, 3)? + 1;
        tail = &tail[2..];
    }
    if tail.first() == Some(&"floor") {
        let f: i32 = tail
            .get(1)
            .ok_or("missing floor")?
            .parse()
            .map_err(|_| "floor")?;
        if !(-1..=max_floor).contains(&f) {
            return Err("floor range");
        }
        floor = (f + 2) as u64;
        tail = &tail[2..];
    }
    let raw = *tail.first().ok_or("missing role")?;
    let role_name = if let Some(s) = raw.strip_prefix("left-") {
        side = 1;
        s
    } else if let Some(s) = raw.strip_prefix("right-") {
        side = 2;
        s
    } else if raw == "left" || raw == "right" {
        side = if raw == "left" { 1 } else { 2 };
        "roof-room"
    } else {
        raw
    };
    let (role, mut a, mut b) = match role_name {
        "outside" => (1, 0, 0),
        "approach-slab" => (2, 0, 0),
        "approach-foundation" => (3, 0, 0),
        "footing" => (4, 0, 0),
        "hall" => (5, 0, 0),
        "landing" => (6, 0, 0),
        "core-slab" => (7, 0, 0),
        "front" => (8, 0, 0),
        "rear" => (9, 0, 0),
        "bath" => (10, 0, 0),
        "bedroom" => (11, 0, 0),
        "bath-wall" => (12, 0, 0),
        "bedroom-wall" => (13, 0, 0),
        "slab" => (14, 0, 0),
        "core-wall" => (15, 0, 0),
        "partition" => (16, 0, 0),
        "front-facade" => (17, 0, 0),
        "rear-facade" => (18, 0, 0),
        "balcony" => (19, 0, 0),
        "balcony-slab" => (20, 0, 0),
        "end" => (21, 0, 0),
        "core-front" => (22, 0, 0),
        "core-rear" => (23, 0, 0),
        "approach" => (24, 0, 0),
        "half-landing" => (25, 0, 0),
        "roof-core" => (26, 0, 0),
        "roof-left" => (27, 1, 0),
        "roof-right" => (27, 2, 0),
        "roof-room" => (28, 0, 0),
        "parapet-left" => (29, 1, 0),
        "parapet-right" => (29, 2, 0),
        _ => {
            if let Some(n) = role_name.strip_prefix("balcony-rail-") {
                (30, number(n, 2)?, 0)
            } else if let Some(n) = role_name.strip_prefix("up-step-") {
                (31, number(n, 8)?, 0)
            } else if let Some(n) = role_name.strip_prefix("return-step-") {
                (32, number(n, 8)?, 0)
            } else if let Some(n) = role_name.strip_prefix("parapet-") {
                (33, number(n, 4)?, 0)
            } else {
                return Err("unknown semantic role");
            }
        }
    };
    match tail.len() {
        1 => {}
        4 if tail[1] == "panel" && a == 0 && b == 0 => {
            a = number(tail[2], 65535)?;
            b = number(tail[3], 65535)?;
        }
        _ => return Err("unknown subslot"),
    }
    Ok((section << 56) | (floor << 48) | (side << 40) | (role << 32) | (a << 16) | b)
}

pub fn slot(stage: Stage, label: &str) -> Result<u64, &'static str> {
    match stage {
        Stage::Building if label == "panel-nine/v1" => Ok(0),
        Stage::Collider if label == "aabb" => Ok(0),
        Stage::Component | Stage::Room => label_slot(label),
        Stage::Portal => {
            let (a, b) = label.split_once("->").ok_or("portal endpoints")?;
            let a = label_slot(a)?;
            let b = label_slot(b)?;
            if a as u32 != 0 || b as u32 != 0 || a == b {
                return Err("portal endpoint slot");
            }
            Ok(a | (b >> 32))
        }
        _ => Err("unsupported slot stage"),
    }
}

/// Provisional successor slot registry. Frozen C1 slot function stays strict.
pub(crate) fn candidate_slot(stage: Stage, label: &str) -> Result<u64, &'static str> {
    match stage {
        Stage::Component | Stage::Room => label_slot_limit(label, 16),
        Stage::Portal => {
            let (a, b) = label.split_once("->").ok_or("portal endpoints")?;
            let a = label_slot_limit(a, 16)?;
            let b = label_slot_limit(b, 16)?;
            if a as u32 != 0 || b as u32 != 0 || a == b {
                return Err("portal endpoint slot");
            }
            Ok(a | (b >> 32))
        }
        _ => slot(stage, label),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn every_generated_role_has_a_unique_slot() {
        use std::collections::BTreeSet;
        for fixture in crate::panel::fixtures() {
            let plan = crate::panel::generate(fixture).unwrap();
            let mut solids = BTreeSet::new();
            for s in &plan.solids {
                assert!(
                    solids.insert(slot(Stage::Component, &s.id).unwrap()),
                    "{}",
                    s.id
                );
            }
            let mut rooms = BTreeSet::new();
            for r in &plan.rooms {
                assert!(rooms.insert(slot(Stage::Room, &r.id).unwrap()), "{}", r.id);
            }
            let mut portals = BTreeSet::new();
            for p in &plan.portals {
                let key = format!("{}->{}", p.from, p.to);
                assert!(portals.insert(slot(Stage::Portal, &key).unwrap()), "{key}");
            }
        }
    }

    #[test]
    fn stable_slots_and_rejection() {
        assert_eq!(slot(Stage::Building, "panel-nine/v1"), Ok(0));
        assert_eq!(
            slot(Stage::Room, "101/section/0/floor/0/left-front"),
            Ok(0x0102010800000000)
        );
        assert_eq!(
            slot(Stage::Room, "103/section/0/floor/0/left-front"),
            Ok(0x0102010800000000)
        );
        assert!(slot(Stage::Room, "101/section/0/floor/10/left-front").is_err());
        assert!(slot(Stage::Component, "101/section/0/floor/0/undefined").is_err());
        assert_ne!(
            slot(
                Stage::Portal,
                "101/section/0/floor/0/hall->101/section/0/floor/0/left-front"
            ),
            slot(
                Stage::Portal,
                "101/section/0/floor/0/hall->101/section/0/floor/0/right-front"
            )
        );
    }
}
