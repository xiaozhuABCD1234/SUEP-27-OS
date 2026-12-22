#![no_std]
#![no_main]
use user_lib::{getpid, println};

#[unsafe(no_mangle)]
fn main(_: usize) -> i32 {
    assert!(getpid() > 1);
    assert_eq!(unsafe { (0x403800 as *const usize).read_volatile() }, 0);
    println!("child exec OK");
    42
}
