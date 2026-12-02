//! Single A03 terrain producer; A01 owns the C1 wire types and hashing.
extern crate self as strata_a03_terrain;

mod nature;
pub mod shared;
pub use nature::*;
pub use shared::*;

pub mod successor;
