//! Diagnostic ABI: no renderer and no network authority.
use super::{Controller, Input, World, V};
use std::cell::RefCell;

struct Demo {
    world: World,
    player: Controller,
}

thread_local! {
    static DEMO: RefCell<Option<Demo>> = const { RefCell::new(None) };
}

#[no_mangle]
pub extern "C" fn a07_reset() -> i32 {
    let world = World::fixture();
    let Some(player) = Controller::spawn(&world, V(-6., 1., 0.)) else {
        return 0;
    };
    DEMO.with(|d| *d.borrow_mut() = Some(Demo { world, player }));
    1
}

#[no_mangle]
pub extern "C" fn a07_advance(ns: u32, x: f64, z: f64, climb: f64, flags: u32) -> i32 {
    DEMO.with(|d| {
        let mut demo = d.borrow_mut();
        let Some(d) = demo.as_mut() else {
            return 0;
        };
        i32::from(d.player.advance(
            &d.world,
            u64::from(ns),
            Input {
                x,
                z,
                climb,
                sprint: flags & 1 != 0,
                crouch: flags & 2 != 0,
                jump: flags & 4 != 0,
            },
            flags & 8 != 0,
        ))
    })
}

#[no_mangle]
pub extern "C" fn a07_read(field: u32) -> f64 {
    DEMO.with(|d| {
        let demo = d.borrow();
        let Some(d) = demo.as_ref() else {
            return f64::NAN;
        };
        let p = d.player.position();
        match field {
            0 => p.0,
            1 => p.1,
            2 => p.2,
            3 => d.player.eye().1,
            4 => d.player.ticks() as f64,
            5 => f64::from(u8::from(d.player.grounded())),
            6 => f64::from(u8::from(d.player.crouched())),
            _ => f64::NAN,
        }
    })
}

#[no_mangle]
pub extern "C" fn a07_recover() -> i32 {
    DEMO.with(|d| {
        let mut demo = d.borrow_mut();
        let Some(d) = demo.as_mut() else {
            return 0;
        };
        i32::from(d.player.recover(&d.world))
    })
}
