#![no_std]

//! Crate root. The seed presented `lattice.rs` and `permutohedral.rs` each
//! beginning with `#![no_std]`; an inner attribute is only legal here, at the
//! crate root, so it appears once here and was removed from the module files.
//! That is the only alteration made to the extracted seed code.

pub mod lattice;
pub mod permutohedral;
