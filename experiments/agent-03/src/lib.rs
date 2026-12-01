//! Legacy standalone fixture. The generator is maintained only in strata-terrain.
pub mod atlas;
#[path = "../../../crates/strata-terrain/src/nature.rs"]
mod nature;
pub use nature::*;
