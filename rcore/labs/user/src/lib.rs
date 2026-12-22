#![no_std]
pub mod console;
pub mod syscall;
pub use syscall::sys_write as write;
use syscall::{sys_exit, syscall};

unsafe extern "Rust" {
    fn main(arg: usize) -> i32;
}

#[unsafe(no_mangle)]
#[unsafe(link_section = ".text.entry")]
pub extern "C" fn _start(arg: usize) -> ! {
    // The loader has already cleared the data and stack pages.
    exit(unsafe { main(arg) })
}

pub fn exit(status: i32) -> ! {
    sys_exit(status);
    loop {
        core::hint::spin_loop()
    }
}
pub fn yield_now() -> isize {
    syscall(124, [0; 3])
}
pub fn time_ms() -> usize {
    syscall(169, [0; 3]) as usize
}

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    println!("user panic");
    exit(-1)
}

pub fn getpid() -> isize {
    syscall(172, [0; 3])
}
pub fn fork() -> isize {
    syscall(220, [0; 3])
}
pub fn exec(name: &str) -> isize {
    syscall(221, [name.as_ptr() as usize, name.len(), 0])
}
pub fn waitpid(pid: isize, status: &mut i32) -> isize {
    loop {
        let r = syscall(260, [pid as usize, status as *mut i32 as usize, 0]);
        if r != -2 {
            return r;
        }
        yield_now();
    }
}

pub const WRONLY: usize = 1;
pub const RDWR: usize = 2;
pub const CREATE: usize = 1 << 9;
pub const TRUNC: usize = 1 << 10;
pub fn open(name: &str, flags: usize) -> isize {
    syscall(56, [name.as_ptr() as usize, name.len(), flags])
}
pub fn close(fd: usize) -> isize {
    syscall(57, [fd, 0, 0])
}
pub fn read(fd: usize, buf: &mut [u8]) -> isize {
    syscall(63, [fd, buf.as_mut_ptr() as usize, buf.len()])
}
