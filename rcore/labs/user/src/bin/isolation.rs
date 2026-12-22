#![no_std]
#![no_main]
use core::arch::asm;
use user_lib::{syscall::syscall, write, yield_now};

#[unsafe(no_mangle)]
fn main(id: usize) -> i32 {
    let p = 0x403000 as *mut usize;
    unsafe {
        p.write_volatile(100 + id);
    }
    yield_now();
    assert_eq!(unsafe { p.read_volatile() }, 100 + id);
    // Reject a kernel pointer, a buffer crossing the guard and a wrapping range.
    for ptr in [0x80200000, 0x403fff, usize::MAX] {
        assert_eq!(syscall(64, [1, ptr, 2]), -1);
    }
    write(
        1,
        [
            b"private A OK\n",
            b"private B OK\n",
            b"private C OK\n",
            b"private D OK\n",
        ][id],
    );
    unsafe {
        match id {
            0 => return 0,
            1 => asm!("sb zero, 0({})",in(reg)0x400000usize),
            2 => asm!("ld zero, 0({})",in(reg)0x80200000usize),
            _ => asm!("jr {}",in(reg)0x405000usize),
        }
    }
    panic!("protection failure")
}
