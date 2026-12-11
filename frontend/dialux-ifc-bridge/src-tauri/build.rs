use std::env;
use std::path::PathBuf;

fn main() {
    // Tell cargo to rerun if the python script changes
    println!("cargo:rerun-if-changed=../python_bridge.py");
    
    // Copy python bridge to target directory for sidecar
    let out_dir = PathBuf::from(env::var("OUT_DIR").unwrap());
    let python_bridge_src = PathBuf::from("src/python_bridge.py");
    let python_bridge_dest = out_dir.join("python_bridge.py");
    
    if python_bridge_src.exists() {
        std::fs::copy(&python_bridge_src, &python_bridge_dest)
            .expect("Failed to copy python_bridge.py");
    }
    
    // Tell cargo to copy the python script as a sidecar
    println!("cargo:rustc-env=PYTHON_BRIDGE_PATH={}", python_bridge_src.display());
}