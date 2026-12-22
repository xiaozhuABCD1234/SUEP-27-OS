fn main() {
    println!("cargo:rerun-if-env-changed=CHAPTER");
    if std::env::var("CHAPTER").unwrap() != "3" {
        println!("cargo:rustc-link-arg-bins=--defsym=PAGED=1");
    }
    println!("cargo:rerun-if-changed=src/linker.ld");
    println!("cargo:rustc-link-arg-bins=-Tsrc/linker.ld");
}
