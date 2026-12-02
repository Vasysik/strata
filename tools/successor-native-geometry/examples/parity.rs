fn main() {
    let a: Vec<_> = std::env::args().collect();
    assert_eq!(a.len(), 4);
    let fixture = std::fs::read(&a[1]).unwrap();
    let n = a[2].parse().unwrap();
    let output = strata_dev_exterior_worker::generate_exact_fixture(&fixture, n).unwrap();
    std::fs::write(&a[3], output).unwrap();
}
