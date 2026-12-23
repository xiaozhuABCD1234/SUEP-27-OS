//! Sv39 on the PH1P100. Page-table frames and private pages are assigned by
//! task slot. The linker reserves the first 192 KiB for the supervisor.
use crate::{COUNT, ENTRY};
use core::{arch::asm, ptr};

const PAGE: usize = 4096;
const TABLES: usize = 0x8023_0000;
const V: usize = 1;
const R: usize = 2;
const W: usize = 4;
const X: usize = 8;
const U: usize = 16;
const AD: usize = 0xc0;
const USER_PAGES: usize = 6;
#[cfg(qemu)]
const MAILBOX_VA: usize = 0x8400_0400;
#[cfg(qemu)]
const MAILBOX_PA: usize = 0x8400_0400;
#[cfg(not(qemu))]
const MAILBOX_VA: usize = 0x8300_0400;
#[cfg(not(qemu))]
const MAILBOX_PA: usize = 0x0190_0400;
const SHARED_MIDDLE: usize = TABLES + (2 + COUNT * (3 + USER_PAGES)) * PAGE;
pub const TOP: usize = ENTRY + 7 * PAGE;
const _: () = assert!(SHARED_MIDDLE + PAGE <= 0x8026_0000);

fn root(id: usize) -> usize {
    assert!(id < COUNT);
    TABLES + (2 + id * (3 + USER_PAGES)) * PAGE
}
fn frame(id: usize) -> usize {
    root(id) + 3 * PAGE
}
fn put(table: usize, index: usize, pa: usize, flags: usize) {
    unsafe {
        (table as *mut usize)
            .add(index)
            .write(((pa >> 12) << 10) | flags | V)
    }
}

pub fn init() {
    unsafe extern "C" {
        static etext: u8;
        static erodata: u8;
    }
    // All roots share the two lower tables of the supervisor identity map.
    unsafe {
        ptr::write_bytes(TABLES as *mut u8, 0, 2 * PAGE);
        ptr::write_bytes(SHARED_MIDDLE as *mut u8, 0, 2 * PAGE);
    }
    put(TABLES, 1, TABLES + PAGE, 0);
    for i in 0..96 {
        let addr = 0x8020_0000 + i * PAGE;
        let perms = if addr < (&raw const etext).addr() {
            R | X
        } else if addr < (&raw const erodata).addr() {
            R
        } else {
            R | W
        };
        put(TABLES + PAGE, i, addr, perms | AD);
    }
    // A supervisor-only page for the 32-bit mailbox.  It is intentionally
    // mapped in every address space so the kernel can read it after satp is on.
    put(TABLES, (MAILBOX_VA >> 21) & 0x1ff, SHARED_MIDDLE, 0);
    put(SHARED_MIDDLE, (MAILBOX_VA >> 12) & 0x1ff, MAILBOX_PA, R | AD);
    for id in 0..COUNT {
        let rt = root(id);
        unsafe {
            ptr::write_bytes(rt as *mut u8, 0, 3 * PAGE);
        }
        put(rt, 2, TABLES, 0);
        put(rt, 0, rt + PAGE, 0);
        put(rt + PAGE, 2, rt + 2 * PAGE, 0);
        // Three RX pages, one data page, a guard, two stack pages.
        for i in 0..USER_PAGES {
            let perm = if i < 3 { R | X } else { R | W };
            put(
                rt + 2 * PAGE,
                if i < 4 { i } else { i + 1 },
                frame(id) + i * PAGE,
                perm | U | AD,
            );
        }
    }
}

#[cfg(not(filesystem))]
pub fn load(id: usize, image: &[u8]) {
    assert!(image.len() <= 4 * PAGE);
    let dst = frame(id) as *mut u8;
    unsafe {
        ptr::write_bytes(dst, 0, USER_PAGES * PAGE);
        ptr::copy_nonoverlapping(image.as_ptr(), dst, image.len());
        asm!("fence.i");
    }
}

pub fn activate(id: usize) {
    let satp = (8usize << 60) | (root(id) >> 12);
    unsafe {
        asm!("csrw satp, {}","sfence.vma",in(reg)satp);
    }
}

// Resolve each leaf, including both ends of unaligned multi-page buffers.
// Adjacent mapped pages in each region have consecutive physical frames.
pub fn translate(id: usize, va: usize, len: usize, write: bool) -> Option<usize> {
    let end = va.checked_add(len.max(1))?;
    if va < ENTRY || end > TOP {
        return None;
    }
    let first = (va - ENTRY) / PAGE;
    let last = (end - 1 - ENTRY) / PAGE;
    let need = V | U | R | if write { W } else { 0 };
    let mut base = 0;
    for i in first..=last {
        let pte = unsafe { ((root(id) + 2 * PAGE) as *const usize).add(i).read() };
        if pte & need != need {
            return None;
        }
        let pa = ((pte >> 10) & ((1usize << 44) - 1)) << 12;
        if i == first {
            base = pa;
        } else if pa != base + (i - first) * PAGE {
            return None;
        }
    }
    Some(base + va % PAGE)
}

#[cfg(processes)]
pub fn duplicate(src: usize, dst: usize) {
    assert_ne!(src, dst);
    unsafe {
        ptr::copy_nonoverlapping(
            frame(src) as *const u8,
            frame(dst) as *mut u8,
            USER_PAGES * PAGE,
        );
        asm!("fence.i");
    }
}

#[cfg(filesystem)]
pub fn load_file(id: usize, disk: &crate::disk::Disk, inode: usize) {
    let pages = unsafe { core::slice::from_raw_parts_mut(frame(id) as *mut u8, USER_PAGES * PAGE) };
    pages.fill(0);
    let n = disk.read(inode, 0, &mut pages[..4 * PAGE]);
    assert_eq!(n, disk.size(inode));
    unsafe {
        asm!("fence.i");
    }
}
