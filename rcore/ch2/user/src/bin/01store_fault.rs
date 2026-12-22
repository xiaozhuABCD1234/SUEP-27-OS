#![no_std]
#![no_main]

#[macro_use]
extern crate user_lib;

#[unsafe(no_mangle)]
fn main() -> i32 {
    println!("Into Test store_fault, we will insert an invalid store operation...");
    println!("Kernel should kill this application!");
    unsafe {
        // Issue a store to an unmapped address without a Rust null dereference.
        core::arch::asm!("sb zero, 0(zero)", options(nostack));
    }
    0
}
