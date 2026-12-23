//! Process lifetime and rCore-style nonblocking waitpid.
use crate::{APPS, Context, Kernel, State, Task, vm};

impl Kernel {
    pub fn init_process(&mut self) {
        self.last_pid = 1;
        self.tasks[0].pid = 1;
        self.tasks[0].state = State::Ready;
        assert!(self.replace(APPS[0].0.as_bytes()));
    }

    pub fn fork(&mut self) -> isize {
        let Some(id) = self.tasks.iter().position(|t| t.state == State::Free) else {
            return -1;
        };
        let Some(pid) = self.last_pid.checked_add(1) else {
            return -1;
        };
        self.last_pid = pid;
        let parent = self.current;
        vm::duplicate(parent, id);
        let mut child = self.tasks[parent];
        child.parent = child.pid;
        child.pid = pid;
        child.cx.x[10] = 0;
        child.preemptions = 0;
        #[cfg(filesystem)]
        self.fs.inherit(&child);
        self.tasks[id] = child;
        pid as isize
    }

    fn replace(&mut self, name: &[u8]) -> bool {
        #[cfg(not(filesystem))]
        {
            let Some((_, image)) = APPS.iter().find(|(s, _)| s.as_bytes() == name) else {
                return false;
            };
            vm::load(self.current, image);
        }
        #[cfg(filesystem)]
        {
            let Some(inode) = self.fs.disk.lookup(name) else {
                return false;
            };
            if inode == 0 || inode > APPS.len() {
                return false;
            }
            vm::load_file(self.current, &self.fs.disk, inode);
        }
        self.tasks[self.current].cx = Context::new(vm::TOP, 0);
        true
    }

    pub fn exec(&mut self, ptr: usize, len: usize) -> isize {
        if !(1..=27).contains(&len) {
            return -1;
        }
        let Some(pa) = vm::translate(self.current, ptr, len, false) else {
            return -1;
        };
        // Copy the name out before replacing the caller's address space.
        let mut name = [0; 27];
        unsafe {
            core::ptr::copy_nonoverlapping(pa as *const u8, name.as_mut_ptr(), len);
        }
        if self.replace(&name[..len]) { 0 } else { -1 }
    }

    pub fn exit(&mut self, status: i32) {
        #[cfg(filesystem)]
        for fd in 3..3 + crate::fs::FDS {
            self.fs.close(&mut self.tasks[self.current], fd);
        }
        let pid = self.tasks[self.current].pid;
        if pid == 1 {
            assert_eq!(status, 0);
            println!("[kernel] init exited 0");
            crate::shutdown(false)
        }
        for t in &mut self.tasks {
            if t.parent == pid {
                t.parent = 1;
            }
        }
        self.tasks[self.current].state = State::Zombie(status);
        self.switch(false);
    }

    pub fn waitpid(&mut self, wanted: isize, addr: usize) -> isize {
        let parent = self.tasks[self.current].pid;
        let mut ret = -1;
        for t in &mut self.tasks {
            if t.state == State::Free
                || t.parent != parent
                || (wanted != -1 && wanted != t.pid as isize)
            {
                continue;
            }
            let State::Zombie(code) = t.state else {
                ret = -2;
                continue;
            };
            if addr != 0 {
                let Some(pa) = vm::translate(self.current, addr, 4, true) else {
                    return -1;
                };
                unsafe {
                    (pa as *mut i32).write_unaligned(code);
                }
            }
            let pid = t.pid;
            *t = Task::EMPTY;
            return pid as isize;
        }
        ret
    }
}
