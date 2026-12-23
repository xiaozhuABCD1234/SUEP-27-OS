use std::{env, fs, io::Write, path::PathBuf, process::Command};

fn main() -> std::io::Result<()> {
    println!("cargo:rerun-if-changed=src/linker.ld");
    println!("cargo:rustc-link-arg=-Tsrc/linker.ld");
    for v in ["CROSS", "APPS", "CHAPTER", "USER_TARGET_DIR"] {
        println!("cargo:rerun-if-env-changed={v}");
    }
    println!("cargo:rustc-check-cfg=cfg(qemu)");
    if env::var("RCORE_QEMU").is_ok() {
        println!("cargo:rustc-cfg=qemu");
    }
    let chapter = env::var("CHAPTER").unwrap().parse::<u8>().unwrap();
    for (minimum, feature) in [
        (4, "paged"),
        (5, "processes"),
        (6, "filesystem"),
        (7, "shell"),
    ] {
        println!("cargo:rustc-check-cfg=cfg({feature})");
        if chapter >= minimum {
            println!("cargo:rustc-cfg={feature}");
        }
    }
    if chapter >= 4 {
        println!("cargo:rustc-link-arg=--defsym=PAGED=1");
    }
    let prefix = env::var("CROSS").unwrap();
    let target = PathBuf::from(env::var("USER_TARGET_DIR").unwrap_or_else(|_| "../user/target".into()))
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
