#![no_std]
#![no_main]
use user_lib::{getpid, println};

#[unsafe(no_mangle)]
fn main(_: usize) -> i32 {
    println!("Hello from user process {}", getpid());
    0
}
