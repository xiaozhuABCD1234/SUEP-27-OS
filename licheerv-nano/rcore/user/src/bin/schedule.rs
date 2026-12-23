#![no_std]
#![no_main]
use user_lib::{time_ms, write, yield_now};

fn ticks() -> usize {
    let t;
    unsafe {
        core::arch::asm!("rdtime {}",out(reg)t);
    }
    t
}

#[unsafe(no_mangle)]
fn main(id: usize) -> i32 {
    let before = time_ms();
    assert_eq!(yield_now(), 0);
    // No ECALL in this interval. The timer must switch between live tasks.
    let start = ticks();
    let mut result = id + 2;
    while ticks().wrapping_sub(start) < 200_000 {
        for _ in 0..32 {
            result = core::hint::black_box(result).wrapping_mul(3);
        }
        for _ in 0..32 {
            result = core::hint::black_box(result).wrapping_mul(0xaaaa_aaaa_aaaa_aaab);
        }
    }
    assert!(time_ms() > before && result == id + 2);
    write(
        1,
        [b"worker A OK\n", b"worker B OK\n", b"worker C OK\n"][id],
    );
    0
}
