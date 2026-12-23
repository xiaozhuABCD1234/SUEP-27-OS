//! Small direct-block subset of the rCore easy-fs layout. All integers on the
//! medium are little endian. No heap, block cache or implicit host filesystem.
const BLOCK: usize = 512;
const BLOCKS: usize = 160;
const INODES: usize = 32;
const DIRECT: usize = 28;
const DATA_MAP: usize = 2 + INODES / 4;
const DATA: usize = DATA_MAP + 1;
const MAGIC: usize = 0x3b800001;

pub struct Disk([u8; BLOCKS * BLOCK]);

impl Disk {
    pub const EMPTY: Self = Self([0; BLOCKS * BLOCK]);
    fn get(&self, pos: usize) -> usize {
        u32::from_le_bytes(self.0[pos..pos + 4].try_into().unwrap()) as usize
    }
    fn set(&mut self, pos: usize, n: usize) {
        self.0[pos..pos + 4].copy_from_slice(&(n as u32).to_le_bytes());
    }
    fn allocate(&mut self, map: usize, limit: usize) -> Option<usize> {
        for i in 0..limit {
            let b = &mut self.0[map * BLOCK + i / 8];
            if *b & (1 << (i % 8)) == 0 {
                *b |= 1 << (i % 8);
                return Some(i);
            }
        }
        None
    }
    fn inode(n: usize) -> usize {
        assert!(n < INODES);
        2 * BLOCK + n * 128
    }
    pub fn format(&mut self) {
        self.0.fill(0);
        for (i, n) in [MAGIC, BLOCKS, 1, INODES / 4, 1, BLOCKS - DATA]
            .into_iter()
            .enumerate()
        {
            self.set(i * 4, n);
        }
        assert_eq!(self.allocate(1, INODES), Some(0));
        self.set(Self::inode(0) + 124, 1); // root directory
        // Reserve both directory blocks so creation cannot fail halfway.
        for i in 0..2 {
            let b = self.allocate(DATA_MAP, BLOCKS - DATA).unwrap();
            self.set(Self::inode(0) + 4 + i * 4, DATA + b);
        }
    }
    pub fn size(&self, id: usize) -> usize {
        self.get(Self::inode(id))
    }
    fn direct(id: usize, offset: usize) -> usize {
        Self::inode(id) + 4 + 4 * (offset / BLOCK)
    }

    pub fn read(&self, id: usize, mut offset: usize, out: &mut [u8]) -> usize {
        let len = out.len().min(self.size(id).saturating_sub(offset));
        let mut n = 0;
        while n < len {
            let block = self.get(Self::direct(id, offset));
            let start = block * BLOCK + offset % BLOCK;
            let take = (len - n).min(BLOCK - offset % BLOCK);
            out[n..n + take].copy_from_slice(&self.0[start..start + take]);
            offset += take;
            n += take;
        }
        n
    }
    pub fn write(&mut self, id: usize, mut offset: usize, data: &[u8]) -> usize {
        if offset > self.size(id) {
            return 0;
        }
        let mut n = 0;
        while n < data.len() && offset < DIRECT * BLOCK {
            let pos = Self::direct(id, offset);
            let mut block = self.get(pos);
            if block == 0 {
                let Some(i) = self.allocate(DATA_MAP, BLOCKS - DATA) else {
                    break;
                };
                block = DATA + i;
                self.set(pos, block);
            }
            let start = block * BLOCK + offset % BLOCK;
            let take = (data.len() - n).min(BLOCK - offset % BLOCK);
            self.0[start..start + take].copy_from_slice(&data[n..n + take]);
            offset += take;
            n += take;
        }
        if offset > self.size(id) {
            self.set(Self::inode(id), offset);
        }
        n
    }
    pub fn truncate(&mut self, id: usize) {
        assert_ne!(id, 0);
        for i in 0..self.size(id).div_ceil(BLOCK) {
            let pos = Self::direct(id, i * BLOCK);
            let k = self.get(pos) - DATA;
            self.0[DATA_MAP * BLOCK + k / 8] &= !(1 << (k % 8));
            self.set(pos, 0);
        }
        self.set(Self::inode(id), 0);
    }
    pub fn lookup(&self, name: &[u8]) -> Option<usize> {
        if name == b"." {
            return Some(0);
        }
        let mut entry = [0; 32];
        for pos in (0..self.size(0)).step_by(32) {
            self.read(0, pos, &mut entry);
            let end = entry[..28].iter().position(|&b| b == 0)?;
            if &entry[..end] == name {
                return Some(u32::from_le_bytes(entry[28..].try_into().unwrap()) as usize);
            }
        }
        None
    }
    pub fn create(&mut self, name: &[u8]) -> Option<usize> {
        if !(1..=27).contains(&name.len())
            || name == b".."
            || name.iter().any(|&b| b == b'/' || !b.is_ascii_graphic())
            || self.lookup(name).is_some()
        {
            return None;
        }
        let id = self.allocate(1, INODES)?;
        let mut entry = [0; 32];
        entry[..name.len()].copy_from_slice(name);
        entry[28..].copy_from_slice(&(id as u32).to_le_bytes());
        assert_eq!(self.write(0, self.size(0), &entry), 32);
        Some(id)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn disk_limits_and_reuse() {
        let mut d = Disk::EMPTY;
        d.format();
        assert_eq!(d.get(0), MAGIC);
        assert!(d.create(b"../x").is_none());
        for i in 1..INODES {
            let name = format!("file{i}");
            assert_eq!(d.create(name.as_bytes()), Some(i));
            assert_eq!(d.lookup(name.as_bytes()), Some(i));
            assert_eq!(d.create(name.as_bytes()), None);
        }
        assert_eq!(d.create(b"overflow"), None);
        let data = [7; DIRECT * BLOCK + 1];
        let mut written = 0;
        for id in 1..INODES {
            written += d.write(id, 0, &data);
        }
        assert_eq!(written, (BLOCKS - DATA - 2) * BLOCK);
        assert_eq!(d.size(1), DIRECT * BLOCK);
        d.truncate(1);
        assert_eq!(d.write(31, 0, &data), DIRECT * BLOCK);
        assert_eq!(d.write(31, 510, b"abcd"), 4);
        let mut b = [0; 6];
        assert_eq!(d.read(31, 509, &mut b), 6);
        assert_eq!(&b, b"\x07abcd\x07");
    }
}
