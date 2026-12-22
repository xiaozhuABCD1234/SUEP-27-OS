// Adapted from rCore-Tutorial-v3 ch2. Include only flat executable images.
use std::{env, fs, io::Write, path::PathBuf, process::Command};

fn main() -> std::io::Result<()> {
    println!("cargo:rerun-if-changed=src/linker-qemu.ld");
    println!("cargo:rustc-link-arg=-Tsrc/linker-qemu.ld");
    println!("cargo:rerun-if-changed=../user/src/bin");
    println!("cargo:rerun-if-env-changed=CROSS");
    let prefix = env::var("CROSS").unwrap_or_else(|_| "riscv64-unknown-elf-".into());
    let target = PathBuf::from("../user/target").join(env::var("TARGET").unwrap()).join("release");
    let out = PathBuf::from(env::var_os("OUT_DIR").unwrap());
    let mut apps = Vec::new();
    for entry in fs::read_dir("../user/src/bin")? {
        let path = entry?.path();
        if path.extension().is_some_and(|ext| ext == "rs") {
            apps.push(path.file_stem().unwrap().to_owned());
        }
    }
    apps.sort();
    assert!((1..=16).contains(&apps.len()));
    let mut table = fs::File::create(out.join("link_app.S"))?;
    writeln!(table, ".section .rodata.apps,\"a\"\n.balign 8\n.global _num_app\n_num_app:\n.quad {}", apps.len())?;
    for i in 0..apps.len() {
        writeln!(table, ".quad app_{i}")?;
    }
    writeln!(table, ".quad apps_end")?;
    for (i, name) in apps.iter().enumerate() {
        let elf = target.join(name);
        let bin = out.join(format!("app_{i}.bin"));
        println!("cargo:rerun-if-changed={}", elf.display());
        let status = Command::new(format!("{prefix}objcopy"))
            .args(["-O", "binary"]).arg(&elf).arg(&bin).status()?;
        assert!(status.success(), "objcopy failed for {}", elf.display());
        assert!((1..=16384).contains(&fs::metadata(&bin)?.len()));
        writeln!(table, "app_{i}:\n.incbin \"{}\"", bin.display())?;
    }
    writeln!(table, "apps_end:")
}
