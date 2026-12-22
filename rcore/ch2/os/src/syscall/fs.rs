//! Output from the active application's image or its user stack.
use crate::batch::user_buffer;

/// Write a UTF-8 buffer to stdout. Reject invalid ranges before dereferencing.
pub fn sys_write(fd: usize, buf: *const u8, len: usize) -> isize {
    if fd != 1 || !user_buffer(buf as usize, len) {
        return -1;
    }
    let bytes = unsafe { core::slice::from_raw_parts(buf, len) };
    let Ok(text) = core::str::from_utf8(bytes) else { return -1 };
    print!("{}", text);
    len as isize
}
