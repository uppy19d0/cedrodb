#![no_main]

use cedrodb::Database;
use libfuzzer_sys::fuzz_target;
use std::fs;

fuzz_target!(|bytes: &[u8]| {
    // Keep the smoke target bounded while still exercising arbitrary framing,
    // lengths, checksums, UTF-8 and operation decoding.
    if bytes.len() > 2 * 1024 * 1024 {
        return;
    }
    let Ok(directory) = tempfile::tempdir() else { return };
    let path = directory.path().join("cedro.log");
    if fs::write(&path, bytes).is_err() {
        return;
    }
    let _ = Database::open(directory.path());
});
