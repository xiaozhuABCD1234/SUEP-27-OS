#![no_std]
#![no_main]
use user_lib::{
    CREATE, RDWR, TRUNC, WRONLY, close, exec, exit, fork, open, println, read, syscall::syscall,
    waitpid, write,
};

#[unsafe(no_mangle)]
fn main(_: usize) -> i32 {
    assert_eq!(open("absent", 0), -1);
    assert_eq!(open("child", TRUNC | WRONLY), -1);
    let fd = open("notes", CREATE | WRONLY);
    assert!(fd >= 3);
    let fd = fd as usize;
    let mut data = [0; 1301];
    for (i, b) in data.iter_mut().enumerate() {
        *b = (i % 251) as u8;
    }
    assert_eq!(write(fd, &data), 1301);
    assert_eq!(read(fd, &mut data), -1);
    assert_eq!(close(fd), 0);
    assert_eq!(close(fd), -1);
    let fd = open("notes", 0) as usize;
    assert_eq!(write(fd, b"x"), -1);
    assert_eq!(syscall(63, [fd, 0x400000, 1]), -1);
    let mut buf = [0; 1301];
    assert_eq!(read(fd, &mut buf[..513]), 513);
    assert_eq!(read(fd, &mut buf[513..]), 788);
    assert_eq!(buf, data);
    assert_eq!(read(fd, &mut buf), 0);
    assert_eq!(close(fd), 0);
    println!("reopen 1301 bytes, EOF, permissions OK");
    let fd = open("notes", 0) as usize;
    let pid = fork();
    if pid == 0 {
        assert_eq!(read(fd, &mut buf[..512]), 512);
        assert_eq!(exec("notes"), -1);
        exec("child");
        exit(99);
    }
    let mut code = 0;
    assert_eq!(waitpid(pid, &mut code), pid);
    assert_eq!(code, 42);
    assert_eq!(read(fd, &mut buf), 789);
    assert_eq!(buf[..789], data[512..]);
    close(fd);
    println!("shared offset and disk exec OK");
    let fd = open("notes", TRUNC | RDWR) as usize;
    assert_eq!(read(fd, &mut buf), 0);
    assert_eq!(write(fd, b"ok"), 2);
    close(fd);
    let fd = open("notes", 0) as usize;
    assert_eq!(read(fd, &mut buf), 2);
    assert_eq!(&buf[..2], b"ok");
    close(fd);
    let dir = open(".", 0) as usize;
    assert_eq!(read(dir, &mut buf), 96);
    assert_eq!(&buf[64..70], b"notes\0");
    close(dir);
    println!("truncate and root directory OK");
    0
}
