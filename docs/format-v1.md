# CedroDB storage format v1

This document specifies the bytes written by CedroDB `0.9.x`. The committed
fixtures in [`tests/fixtures`](../tests/fixtures) are compatibility evidence;
the test suite must fail if the current writer changes their bytes.

## Database log

`cedro.log` begins with this 16-byte header:

| Offset | Size | Value |
| ---: | ---: | --- |
| 0 | 8 | ASCII `CEDRODB` followed by NUL |
| 8 | 4 | Little-endian `1` |
| 12 | 4 | Little-endian `0` (reserved) |

Every following frame is encoded as:

| Field | Size | Encoding |
| --- | ---: | --- |
| Payload length | 4 | little-endian `u32` |
| Length complement | 4 | bitwise NOT of the length |
| Payload CRC32 | 4 | CRC32 of the payload bytes |
| Payload | variable | UTF-8 JSON `{"ops":[...]}` |

The payload is a complete transaction. Operations are applied in order only
after the length, checksum and JSON have all been validated. A short final
frame is treated as an interrupted tail and truncated to the previous valid
boundary. A complete frame with an invalid checksum, invalid JSON or invalid
operation is corruption and is not silently repaired.

## Backup container

Backups begin with a 16-byte `CEDROBAK`/NUL magic and version 1 header. The
next 16 bytes contain, in little endian, the source log length, the source log
CRC32 and a reserved zero. The remaining bytes are an exact copy of the
16-byte database header and log frames. Restore validates the entire source
before creating the destination and never overwrites an existing path.

CRC32 is an accidental-corruption check, not authentication or encryption.
Applications must protect logs and backups from untrusted writers. A future
incompatible format requires a new version and a migration/fixture update;
existing v1 readers must remain able to open every published v1 fixture.
