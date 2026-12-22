use std::{env, fs, io::Write, path::PathBuf, process::Command};

fn main() -> std::io::Result<()> {
    println!("cargo:rerun-if-changed=src/linker.ld");
    println!("cargo:rustc-link-arg=-Tsrc/linker.ld");
    for v in ["CROSS", "APPS", "CHAPTER"] {
        println!("cargo:rerun-if-env-changed={v}");
    }
    println!("cargo:rustc-check-cfg=cfg(paged)");
    println!("cargo:rustc-check-cfg=cfg(processes)");
    println!("cargo:rustc-check-cfg=cfg(filesystem)");
    if env::var("CHAPTER").unwrap().parse::<u8>().unwrap() >= 6 {
        println!("cargo:rustc-cfg=filesystem");
    }
    if env::var("CHAPTER").unwrap().parse::<u8>().unwrap() >= 5 {
        println!("cargo:rustc-cfg=processes");
    }
    if env::var("CHAPTER").unwrap() != "3" {
        println!("cargo:rustc-cfg=paged");
        println!("cargo:rustc-link-arg=--defsym=PAGED=1");
    }
    let prefix = env::var("CROSS").unwrap();
    let target = PathBuf::from("../user/target")
        .join(env::var("TARGET").unwrap())
        .join("release");
    let out = PathBuf::from(env::var_os("OUT_DIR").unwrap());
    let mut table = fs::File::create(out.join("apps.rs"))?;
    writeln!(table, "static APPS: &[(&str, &[u8])] = &[")?;
    for name in env::var("APPS").unwrap().split_whitespace() {
        let elf = target.join(name);
        let bin = out.join(format!("{name}.bin"));
        println!("cargo:rerun-if-changed={}", elf.display());
        let status = Command::new(format!("{prefix}objcopy"))
            .args(["-O", "binary"])
            .arg(&elf)
            .arg(&bin)
            .status()?;
        assert!(status.success(), "objcopy failed for {}", elf.display());
        assert!((1..=16384).contains(&fs::metadata(&bin)?.len()));
        writeln!(table, "({name:?},include_bytes!({bin:?})),")?;
    }
    writeln!(table, "];")
}
