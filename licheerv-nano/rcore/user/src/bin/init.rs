#![no_std]
#![no_main]
use user_lib::{exec, exit, fork, getpid, println, syscall::syscall, waitpid};

#[unsafe(no_mangle)]
fn main(_: usize) -> i32 {
    let mut status = 0;
    assert_eq!(getpid(), 1);
    assert_eq!(waitpid(-1, &mut status), -1);
    let p = 0x403800 as *mut usize;
    unsafe {
        p.write_volatile(123);
    }
    let pid = fork();
    if pid == 0 {
        assert_eq!(getpid(), 2);
        assert_eq!(unsafe { p.read_volatile() }, 123);
        unsafe {
            p.write_volatile(456);
        }
        assert_eq!(exec("missing"), -1);
        exec("child");
        exit(99);
    }
    assert_eq!(pid, 2);
    // A failed status copy must leave the zombie available for a retry.
    loop {
        let r = syscall(260, [pid as usize, 0x400000, 0]);
        if r != -2 {
            assert_eq!(r, -1);
            break;
        }
        user_lib::yield_now();
    }
    assert_eq!(waitpid(pid, &mut status), pid);
    assert_eq!(status, 42);
    assert_eq!(unsafe { p.read_volatile() }, 123);
    assert_eq!(waitpid(pid, &mut status), -1);
    println!("fork isolation, exec, wait 42 OK");
    for expected in 3..=5 {
        let child = fork();
        if child == 0 {
            exit(-7);
        }
        assert_eq!(child, expected);
    }
    assert_eq!(fork(), -1);
    for pid in (3..=5).rev() {
        assert_eq!(waitpid(pid, &mut status), pid);
        assert_eq!(status, -7);
    }
    let pid = fork();
    if pid == 0 {
        let child = fork();
        if child == 0 {
            exit(17);
        }
        assert_eq!(child, 7);
        exit(16);
    }
    assert_eq!(waitpid(6, &mut status), 6);
    assert_eq!(status, 16);
    assert_eq!(waitpid(-1, &mut status), 7);
    assert_eq!(status, 17);
    assert_eq!(waitpid(-1, &mut status), -1);
    println!("zombies, reuse, orphan adoption OK");
    0
}
