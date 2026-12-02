// No unsafe blocks or pointer dereferences. The export symbol names are unique.
use std::sync::OnceLock;
static VECTORS: OnceLock<String> = OnceLock::new();
fn vectors() -> &'static String {
    VECTORS.get_or_init(strata_world::fixture::vector_text)
}
#[unsafe(no_mangle)]
pub extern "C" fn strata_c1_vector_len() -> usize {
    vectors().len()
}
#[unsafe(no_mangle)]
pub extern "C" fn strata_c1_vector_ptr() -> *const u8 {
    vectors().as_ptr()
}

mod stream;

mod development;
