# Security policy

## Supported versions

Security fixes are applied to the latest release on `main`. Before `1.0.0`,
the on-disk format and APIs are still being finalized; do not assume that a
pre-release can receive every backported fix.

## Reporting a vulnerability

Please do not open a public issue for a suspected vulnerability. Use GitHub's
private **Report a vulnerability** action on the
[CedroDB security page](https://github.com/uppy19d0/cedrodb/security) and
include the affected version, platform, reproduction, impact and any required
input file. If private reporting is unavailable, open an issue containing only
the word `SECURITY` and no exploit details so the maintainers can provide a
private channel.

CedroDB is an embedded, local-first database. It does not authenticate log
files, encrypt data, provide a network server or isolate untrusted callers.
Applications must protect database directories, backups, model credentials and
the process that opens a database.

## Response expectations

We will acknowledge a private report within 7 days, investigate the report,
and coordinate disclosure after a fix or mitigation is available. Please allow
reasonable time for a patch before publishing exploit details.
