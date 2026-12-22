// Keep the tutorial's linker script and entry point on both platforms.
fn main() {
    println!("cargo:rerun-if-changed=src/linker-qemu.ld");
    println!("cargo:rustc-link-arg=-Tsrc/linker-qemu.ld");
}
