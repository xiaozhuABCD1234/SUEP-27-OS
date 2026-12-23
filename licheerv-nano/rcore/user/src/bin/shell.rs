#![no_std]
#![no_main]
use user_lib::{
    CREATE, TRUNC, WRONLY, close, exec, exit, fork, open, print, println, read, waitpid, write,
    yield_now,
};

fn rvos() {
    let mut status = [0u32; 12];
    if user_lib::syscall::syscall(500, [status.as_mut_ptr() as usize, 48, 0]) < 0 {
        println!("small core mailbox unavailable");
        return;
    }
    let state = match status[3] {
        0 => "STARTING",
        1 => "RUNNING",
        2 => "FAULT",
        3 => "OFFLINE",
        _ => "UNKNOWN",
    };
    println!("Core: C906L 700MHz");
    println!("Status: {}", state);
    println!("Current: {}", if status[5] == 0 { "A" } else { "B" });
    println!("Task A: {}", status[6]);
    println!("Task B: {}", status[7]);
    println!("Preemptions: {}", status[8]);
    if status[3] == 2 {
        println!("Fault: cause={} pc={:#x}", status[9], status[10]);
    }
    if status[11] & 1 != 0 {
        println!("Heartbeat: stalled");
    }
}

fn list() {
    let fd = open(".", 0);
    if fd < 0 {
        println!("cannot open directory");
        return;
    }
    let mut entry = [0; 32];
    while read(fd as usize, &mut entry) == 32 {
        let n = entry[..28].iter().position(|&b| b == 0).unwrap_or(28);
        write(1, &entry[..n]);
        println!("");
    }
    close(fd as usize);
}
fn cat(name: &str) {
    let fd = open(name, 0);
    if fd < 0 {
        println!("file not found");
        return;
    }
    let mut buf = [0; 128];
    loop {
        let n = read(fd as usize, &mut buf);
        if n <= 0 {
            break;
        }
        write(1, &buf[..n as usize]);
    }
    close(fd as usize);
    println!("");
}
fn save(args: &str) {
    let Some((name, text)) = args.split_once(' ') else {
        println!("usage: write FILE TEXT");
        return;
    };
    let fd = open(name, CREATE | TRUNC | WRONLY);
    if fd < 0 {
        println!("cannot open for writing");
        return;
    }
    let n = write(fd as usize, text.as_bytes());
    close(fd as usize);
    if n == text.len() as isize {
        println!("saved {} bytes", n);
    } else {
        println!("disk full");
    }
}
fn run(name: &str) {
    let pid = fork();
    if pid < 0 {
        println!("process table full");
        return;
    }
    if pid == 0 {
        exec(name);
        println!("unknown command");
        exit(127);
    }
    let mut code = 0;
    if waitpid(pid, &mut code) == pid {
        println!("exit {}", code);
    }
}

fn command(line: &str) -> bool {
    let (cmd, args) = line.split_once(' ').unwrap_or((line, ""));
    let args = args.trim_start();
    match cmd {
        "" => {}
        "help" => println!("help ls cat FILE | write FILE TEXT | echo TEXT | rvos | hello child | exit"),
        "rvos" => rvos(),
        "ls" => list(),
        "cat" => cat(args),
        "write" => save(args),
        "echo" => println!("{}", args),
        "exit" => return false,
        "shell" => println!("shell already running"),
        _ if !args.is_empty() => println!("program takes no arguments"),
        _ => run(cmd),
    }
    true
}

#[unsafe(no_mangle)]
fn main(_: usize) -> i32 {
    println!("Type help for commands");
    let mut line = [0; 128];
    let mut n = 0;
    let mut last_cr = false;
    print!("rcore$ ");
    loop {
        let mut b = [0];
        if read(0, &mut b) != 1 {
            yield_now();
            continue;
        }
        if last_cr && b[0] == b'\n' {
            last_cr = false;
            continue;
        }
        last_cr = b[0] == b'\r';
        match b[0] {
            b'\r' | b'\n' => {
                println!("");
                if !command(core::str::from_utf8(&line[..n]).unwrap().trim()) {
                    break;
                }
                n = 0;
                print!("rcore$ ");
            }
            8 | 127 if n > 0 => {
                n -= 1;
                print!("\x08 \x08");
            }
            3 => {
                n = 0;
                println!("^C");
                print!("rcore$ ");
            }
            0x20..=0x7e if n < line.len() => {
                line[n] = b[0];
                n += 1;
                write(1, &b);
            }
            _ => {}
        }
    }
    println!("bye");
    0
}
