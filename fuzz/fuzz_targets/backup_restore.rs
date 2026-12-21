#![no_main]

use cedrodb::Database;
use libfuzzer_sys::fuzz_target;
use std::fs;

fuzz_target!(|bytes: &[u8]| {
    let Ok(source) = tempfile::NamedTempFile::new() else { return };
    if fs::write(source.path(), bytes).is_err() { return; }
    let Ok(destination) = tempfile::tempdir() else { return };
    let _ = Database::restore_backup(source.path(), destination.path().join("db"));
});
