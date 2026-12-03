//! Compatibility library for the frozen standalone gallery. One algorithm source.
#![forbid(unsafe_code)]

#[path = "../../../crates/strata-decay/src/algorithm.rs"]
mod algorithm;

pub use algorithm::*;
