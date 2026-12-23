//! File descriptors index shared open-file descriptions. A fork shares the
//! cursor, while a second open of the same inode creates an independent one.
use crate::{APPS, COUNT, Kernel, Task, disk::Disk, vm};
pub const FDS: usize = 6;
const CREATE: usize = 1 << 9;
const TRUNC: usize = 1 << 10;

#[derive(Clone, Copy)]
struct File {
    inode: usize,
    offset: usize,
    refs: usize,
    mode: usize,
}
pub struct Fs {
    pub disk: Disk,
    files: [File; COUNT * FDS],
}
impl Fs {
    pub const EMPTY: Self = Self {
        disk: Disk::EMPTY,
        files: [File {
            inode: 0,
            offset: 0,
            refs: 0,
            mode: 0,
        }; COUNT * FDS],
    };
    pub fn init(&mut self) {
        self.disk.format();
        for (name, data) in APPS {
            let inode = self.disk.create(name.as_bytes()).unwrap();
            assert_eq!(self.disk.write(inode, 0, data), data.len());
        }
    }
    pub fn inherit(&mut self, t: &Task) {
        for &h in &t.fds {
            if h != 0 {
                self.files[h - 1].refs += 1;
            }
        }
    }
    pub fn close(&mut self, t: &mut Task, fd: usize) -> isize {
        let Some(h) = fd.checked_sub(3).and_then(|i| t.fds.get_mut(i)) else {
            return -1;
        };
        if *h == 0 {
            return -1;
        }
        self.files[*h - 1].refs -= 1;
        *h = 0;
        0
    }
}
impl Kernel {
    pub fn open(&mut self, ptr: usize, len: usize, flags: usize) -> isize {
        let mode = flags & 3;
        if mode == 3
            || flags & !(3 | CREATE | TRUNC) != 0
            || (flags & TRUNC != 0 && mode == 0)
            || !(1..=27).contains(&len)
        {
            return -1;
        }
        let Some(pa) = vm::translate(self.current, ptr, len, false) else {
            return -1;
        };
        let name = unsafe { core::slice::from_raw_parts(pa as *const u8, len) };
        let task = &mut self.tasks[self.current];
        let Some(i) = task.fds.iter().position(|&h| h == 0) else {
            return -1;
        };
        let Some(j) = self.fs.files.iter().position(|f| f.refs == 0) else {
            return -1;
        };
        let disk = &mut self.fs.disk;
        let inode = match disk.lookup(name) {
            Some(n) => n,
            None if flags & CREATE != 0 => match disk.create(name) {
                Some(n) => n,
                None => return -1,
            },
            _ => return -1,
        };
        // The root and installed program files are read-only.
        if inode <= APPS.len() && mode != 0 {
            return -1;
        }
        if flags & TRUNC != 0 {
            disk.truncate(inode);
        }
        self.fs.files[j] = File {
            inode,
            offset: 0,
            refs: 1,
            mode,
        };
        task.fds[i] = j + 1;
        (i + 3) as isize
    }

    pub fn file_io(&mut self, fd: usize, ptr: usize, len: usize, write: bool) -> isize {
        let Some(i) = fd
            .checked_sub(3)
            .and_then(|i| self.tasks[self.current].fds.get(i))
            .and_then(|h| h.checked_sub(1))
        else {
            return -1;
        };
        let f = &mut self.fs.files[i];
        if (write && f.mode == 0) || (!write && f.mode == 1) {
            return -1;
        }
        let Some(pa) = vm::translate(self.current, ptr, len, !write) else {
            return -1;
        };
        let n = if write {
            let bytes = unsafe { core::slice::from_raw_parts(pa as *const u8, len) };
            self.fs.disk.write(f.inode, f.offset, bytes)
        } else {
            let bytes = unsafe { core::slice::from_raw_parts_mut(pa as *mut u8, len) };
            self.fs.disk.read(f.inode, f.offset, bytes)
        };
        f.offset += n;
        if write && n == 0 && len != 0 {
            -1
        } else {
            n as isize
        }
    }
}

impl Kernel {
    // Nonblocking console input. A negative SBI result means the RX FIFO is empty.
    pub fn stdin(&self, ptr: usize, len: usize) -> isize {
        if len == 0 {
            return 0;
        }
        let Some(pa) = vm::translate(self.current, ptr, 1, true) else {
            return -1;
        };
        let byte = crate::sbi::console_getchar();
        if byte > 255 {
            return 0;
        }
        unsafe {
            (pa as *mut u8).write(byte as u8);
        }
        1
    }
}
