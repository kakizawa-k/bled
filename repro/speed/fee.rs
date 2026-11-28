@@SOURCE@@
fn main() {
    let text = std::fs::read_to_string("inputs.txt").unwrap();
    let xs: Vec<u32> = text.split_whitespace().map(|x| x.parse().unwrap()).collect();
    for _ in 0..10 {
        let start = std::time::Instant::now();
        let mut sum = 0;
        for (i, &x) in std::hint::black_box(&xs).iter().enumerate() {
            if free(x) { sum += 1 + i % 127; }
        }
        println!("B {} {}", start.elapsed().as_nanos(), std::hint::black_box(sum));
    }
}
