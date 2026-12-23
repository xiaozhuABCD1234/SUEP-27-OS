#![no_std]
#![no_main]
use core::arch::{asm, global_asm};
#[macro_use]
mod console;
#[cfg(filesystem)]
mod disk;
#[cfg(filesystem)]
mod fs;
mod sbi;
use sbi::{console_putchar, shutdown};

global_asm!(include_str!("entry.asm"), include_str!("trap.S"));
include!(concat!(env!("OUT_DIR"), "/apps.rs"));

#[cfg(processes)]
mod process;
#[cfg(paged)]
mod vm;
#[cfg(paged)]
const ENTRY: usize = 0x400000;
#[cfg(paged)]
const COUNT: usize = 4;
#[cfg(not(paged))]
const COUNT: usize = 3;
#[cfg(not(paged))]
const ENTRY: usize = 0x8021_0000;
#[cfg(not(paged))]
const STACK: usize = 8192;
#[cfg(not(paged))]
const TOP: usize = 0x8022_0000;
const TIMER: usize = (1 << 63) | 5;
#[cfg(paged)]
const RVOS_STATUS: usize = 500;
#[cfg(paged)]
#[cfg(qemu)]
const MAILBOX: usize = 0x8400_0400;
// SG2002 keeps the mailbox in on-chip memory at 0x01900400.  rCore runs
// behind Sv39, so the kernel reaches it through the supervisor-only alias
// installed by vm::init (physical page 0x01900000 at virtual 0x83000000).
#[cfg(paged)]
#[cfg(not(qemu))]
const MAILBOX: usize = 0x8300_0400;
#[cfg(paged)]
const MB_WORDS: usize = 12;
#[cfg(paged)]
const MB_SEQUENCE: usize = 2;
#[cfg(paged)]
const MB_STATE: usize = 3;
#[cfg(paged)]
const MB_FLAGS: usize = 11;
#[cfg(paged)]
const MB_MAGIC: u32 = 0x4c4e_414d;
#[cfg(paged)]
const MB_VERSION: u32 = 1;
#[cfg(paged)]
const RVOS_RUNNING: u32 = 1;
#[cfg(paged)]
const RVOS_OFFLINE: u32 = 3;
#[cfg(paged)]
const RVOS_STALE_MS: usize = 2_000;
#[cfg(paged)]
const RVOS_STALE_FLAG: u32 = 1;
unsafe extern "C" {
    fn __alltraps();
    fn __restore(cx: *const Context) -> !;
    static mut sbss: u8;
    static mut ebss: u8;
}

#[repr(C)]
#[derive(Copy, Clone)]
struct Context {
    x: [usize; 32],
    status: usize,
    pc: usize,
}
impl Context {
    const EMPTY: Self = Self {
        x: [0; 32],
        status: 0,
        pc: 0,
    };
    fn new(sp: usize, arg: usize) -> Self {
        let mut cx = Self::EMPTY;
        cx.pc = ENTRY;
        cx.status = 1 << 5; // SPIE=1, SPP=U
        cx.x[2] = sp;
        cx.x[10] = arg;
        cx
    }
}
#[repr(u8)]
#[derive(Copy, Clone, PartialEq)]
enum State {
    Free,
    Ready,
    #[cfg(processes)]
    Zombie(i32),
}
#[derive(Copy, Clone)]
struct Task {
    #[cfg(filesystem)]
    fds: [usize; fs::FDS],
    cx: Context,
    state: State,
    #[cfg(processes)]
    pid: usize,
    #[cfg(processes)]
    parent: usize,
    preemptions: usize,
}
impl Task {
    const EMPTY: Self = Self {
        #[cfg(filesystem)]
        fds: [0; fs::FDS],
        cx: Context::EMPTY,
        state: State::Free,
        preemptions: 0,
        #[cfg(processes)]
        pid: 0,
        #[cfg(processes)]
        parent: 0,
    };
}
struct Kernel {
    #[cfg(filesystem)]
    fs: fs::Fs,
    #[cfg(processes)]
    last_pid: usize,
    tasks: [Task; COUNT],
    current: usize,
    ticks_per_ms: usize,
    yields: usize,
    #[cfg(paged)]
    rvos_sequence: u32,
    #[cfg(paged)]
    rvos_seen_ms: usize,
    #[cfg(paged)]
    rvos_seen: bool,
}
static mut KERNEL: Kernel = Kernel {
    #[cfg(filesystem)]
    fs: fs::Fs::EMPTY,
    tasks: [Task::EMPTY; COUNT],
    #[cfg(processes)]
    last_pid: 0,
    current: 0,
    ticks_per_ms: 0,
    yields: 0,
    #[cfg(paged)]
    rvos_sequence: 0,
    #[cfg(paged)]
    rvos_seen_ms: 0,
    #[cfg(paged)]
    rvos_seen: false,
};
fn ticks() -> usize {
    let t;
    unsafe {
        asm!("rdtime {}",out(reg)t);
    }
    t
}
impl Kernel {
    fn timer(&self) {
        let deadline = ticks() + self.ticks_per_ms;
        assert_eq!(sbi_rt::set_timer(deadline as u64).error, 0);
    }
    fn start(&mut self, _dtb: usize) -> ! {
        self.ticks_per_ms = if cfg!(qemu) { 10_000 } else { 25_000 };
        #[cfg(not(paged))]
        {
            println!("[ch3] round robin 1 ms");
            unsafe {
                core::ptr::write_bytes(ENTRY as *mut u8, 0, TOP - ENTRY);
                core::ptr::copy_nonoverlapping(
                    APPS[0].1.as_ptr(),
                    ENTRY as *mut u8,
                    APPS[0].1.len(),
                );
                asm!("fence.i");
            }
            for (i, t) in self.tasks.iter_mut().enumerate() {
                t.cx = Context::new(TOP - i * STACK, i);
                t.state = State::Ready;
            }
        }
        #[cfg(paged)]
        {
            vm::init();
            #[cfg(processes)]
            {
                #[cfg(not(filesystem))]
                println!("[ch5] processes");
                #[cfg(filesystem)]
                {
                    #[cfg(not(shell))]
                    println!("[ch6] easy-fs RAM disk");
                    #[cfg(shell)]
                    println!("[shell] rCore RV64");
                    self.fs.init();
                }
                self.init_process();
            }
            #[cfg(not(processes))]
            {
                println!("[ch4] Sv39");
                for (i, t) in self.tasks.iter_mut().enumerate() {
                    vm::load(i, APPS[0].1);
                    t.cx = Context::new(vm::TOP, i);
                    t.state = State::Ready;
                }
            }
            vm::activate(0);
        }
        unsafe {
            asm!("csrc sstatus, 2", "csrsi scounteren, 2", "csrw stvec, {}", "csrs sie, {}",in(reg)__alltraps as *const (),in(reg)32usize);
        }
        self.timer();
        unsafe { __restore(&self.tasks[0].cx) }
    }
    fn switch(&mut self, timer: bool) {
        let old = self.current;
        for step in 1..=COUNT {
            let next = (old + step) % COUNT;
            if self.tasks[next].state == State::Ready {
                if timer && next != old {
                    self.tasks[old].preemptions += 1;
                }
                #[cfg(paged)]
                if next != old {
                    vm::activate(next);
                }
                self.current = next;
                return;
            }
        }
        #[cfg(not(paged))]
        {
            let [a, b, c] = self.tasks.map(|t| t.preemptions);
            println!("[ch3] preemptions {} {} {} yields {}", a, b, c, self.yields);
            assert!(a > 0 && b > 0 && c > 0 && self.yields == 3);
        }
        #[cfg(all(paged, not(processes)))]
        println!("[ch4] all tasks retired");
        shutdown(false)
    }
    fn write(&self, fd: usize, ptr: usize, len: usize) -> isize {
        #[cfg(not(paged))]
        {
            let sp = TOP - self.current * STACK;
            let valid = |lo, hi| ptr >= lo && ptr.checked_add(len).is_some_and(|end| end <= hi);
            if fd != 1 || !(valid(ENTRY, ENTRY + 16384) || valid(sp - STACK, sp)) {
                return -1;
            }
        }
        #[cfg(paged)]
        let ptr = match vm::translate(self.current, ptr, len, false) {
            Some(pa) if fd == 1 => pa,
            _ => return -1,
        };
        for &b in unsafe { core::slice::from_raw_parts(ptr as *const u8, len) } {
            console_putchar(b as usize);
        }
        len as isize
    }
    fn syscall(&mut self) {
        let id = self.current;
        let cx = &mut self.tasks[id].cx;
        cx.pc += 4;
        let [a, b, c] = [cx.x[10], cx.x[11], cx.x[12]];
        let ret = match cx.x[17] {
            #[cfg(filesystem)]
            56 => self.open(a, b, c),
            #[cfg(filesystem)]
            57 => self.fs.close(&mut self.tasks[id], a),
            #[cfg(filesystem)]
            63 if cfg!(shell) && a == 0 => self.stdin(b, c),
            #[cfg(filesystem)]
            63 => self.file_io(a, b, c, false),
            #[cfg(filesystem)]
            64 if a >= 3 => self.file_io(a, b, c, true),
            64 => self.write(a, b, c),
            93 => {
                #[cfg(processes)]
                self.exit(a as i32);
                #[cfg(not(processes))]
                {
                    assert_eq!(a, 0);
                    self.tasks[id].state = State::Free;
                    self.switch(false);
                }
                return;
            }
            124 => {
                self.yields += 1;
                self.switch(false);
                0
            }
            #[cfg(processes)]
            172 => self.tasks[id].pid as isize,
            #[cfg(processes)]
            220 => self.fork(),
            #[cfg(processes)]
            221 => self.exec(a, b),
            #[cfg(processes)]
            260 => self.waitpid(a as isize, b),
            169 => (ticks() / self.ticks_per_ms) as isize,
            #[cfg(paged)]
            RVOS_STATUS => self.rvos_status(a, b),
            _ => -1,
        };
        self.tasks[id].cx.x[10] = ret as usize;
    }

    #[cfg(paged)]
    fn rvos_status(&mut self, ptr: usize, len: usize) -> isize {
        if len < MB_WORDS * 4 {
            return -1;
        }
        let Some(dst) = vm::translate(self.current, ptr, MB_WORDS * 4, true) else {
            return -1;
        };
        let source = MAILBOX as *const u32;
        for _ in 0..8 {
            let begin = unsafe { source.add(2).read_volatile() };
            if begin & 1 != 0 {
                continue;
            }
            // Order the payload reads after the first sequence read.
            core::sync::atomic::fence(core::sync::atomic::Ordering::Acquire);
            let mut words = [0u32; MB_WORDS];
            for (i, word) in words.iter_mut().enumerate() {
                *word = unsafe { source.add(i).read_volatile() };
            }
            core::sync::atomic::fence(core::sync::atomic::Ordering::Acquire);
            let end = unsafe { source.add(2).read_volatile() };
            if begin == end && end & 1 == 0 && words[0] == MB_MAGIC && words[1] == MB_VERSION {
                // The small core publishes a new sequence for every timer
                // interrupt.  If a running core stops publishing, repeated
                // queries must not keep claiming RUNNING forever.
                if words[MB_STATE] == RVOS_RUNNING {
                    let now = ticks() / self.ticks_per_ms;
                    if words[MB_SEQUENCE] != self.rvos_sequence || !self.rvos_seen {
                        self.rvos_sequence = words[MB_SEQUENCE];
                        self.rvos_seen_ms = now;
                        self.rvos_seen = true;
                    } else if now.saturating_sub(self.rvos_seen_ms) >= RVOS_STALE_MS {
                        words[MB_STATE] = RVOS_OFFLINE;
                        words[MB_FLAGS] |= RVOS_STALE_FLAG;
                    }
                }
                unsafe {
                    core::ptr::copy_nonoverlapping(
                        words.as_ptr() as *const u8,
                        dst as *mut u8,
                        MB_WORDS * 4,
                    );
                }
                return 0;
            }
        }
        -1
    }
}
#[unsafe(no_mangle)]
extern "C" fn rust_main(hartid: usize, dtb: usize) -> ! {
    unsafe { asm!("csrc sstatus, 2") }
    if hartid != 0 {
        loop {
            unsafe { asm!("wfi") }
        }
    }
    unsafe {
        let start = &raw mut sbss;
        core::ptr::write_bytes(start, 0, (&raw mut ebss).addr() - start.addr());
        (*(&raw mut KERNEL)).start(dtb)
    }
}

// One hart. SIE stays clear throughout this handler. No kernel continuation
// survives a switch, so all tasks can share one supervisor stack.
#[unsafe(no_mangle)]
extern "C" fn trap_handler(cx: &mut Context) -> *const Context {
    let (cause, bad): (usize, usize);
    unsafe {
        asm!("csrr {}, scause","csrr {}, stval",out(reg)cause,out(reg)bad);
    }
    let k = unsafe { &mut *(&raw mut KERNEL) };
    debug_assert_eq!(cx.status & 0x100, 0);
    k.tasks[k.current].cx = *cx;
    match cause {
        TIMER => {
            k.timer();
            k.switch(true);
        }
        8 => k.syscall(),
        #[cfg(paged)]
        12 | 13 | 15 => {
            println!("fault task={} cause={} pc={:#x} va={:#x}", k.current, cause, cx.pc, bad);
            #[cfg(processes)]
            k.exit(-2);
            #[cfg(not(processes))]
            {
                k.tasks[k.current].state = State::Free;
                k.switch(false);
            }
        }
        _ => panic!("trap {} pc={:#x} addr={:#x}", cause, cx.pc, bad),
    }
    &k.tasks[k.current].cx
}

#[panic_handler]
fn panic(info: &core::panic::PanicInfo) -> ! {
    println!("kernel panic {}", info);
    shutdown(true)
}
