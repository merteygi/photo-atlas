# Photo Atlas security

Portable builds are **unsigned test candidates**. No public certificate or Microsoft certification is claimed. Use a standard Windows account on a trusted PC. Never bypass an antivirus alert or enterprise restriction. If a security check fails, stop and investigate.

## Verify before opening

1. Check the source commit and successful Portable Windows run in GitHub Actions. Avoid third-party mirrors.
2. Extract the Actions wrapper. In PowerShell run `Get-FileHash .\PhotoAtlas-Windows-x64.zip -Algorithm SHA256`. Compare the entire hash with the scan step in the trusted run. A checksum supplied alongside a modified archive cannot establish publisher identity.
3. Extract the inner ZIP into a fresh folder on a trusted writable drive. Scan the whole folder with updated Microsoft Defender. Keep the executable and its supporting files together. Never merge with an old or untrusted copy.
4. Open PhotoAtlas.exe and select trusted photo folders outside the application. Cancel exits. Stop with Ctrl+C before ejecting the drive.

A writable SSD can be modified by anyone with access. Reverify a fresh package after using an untrusted machine. Do not open untrusted media. Image codecs and dependencies can have vulnerabilities. Protect the cache like the photos themselves. Local processes under your account can access private data. This viewer is not a sandbox.

## Maintainers

The Windows workflow checks wheel hashes, audits known Python dependency vulnerabilities, runs unit and packaged smoke tests and requires Defender before exporting a candidate. If the runner lacks working Defender, export stops. No automatic release. Review all bundled native libraries, licenses, notices and security advisories before public distribution. Refresh the wheel lock for security updates. Never store signing keys in this repository.

Report vulnerabilities privately through GitHub private vulnerability reporting if available, or request a private contact in an issue without disclosing sensitive details. Use synthetic samples only.

### Portable candidate checks

The runner's real-time protection status is logged separately. Export requires enabled Defender with signatures at most two days old and successful on-demand scans of both the folder and ZIP. Keep real-time protection enabled on your own PC.

Until 1 February 2027 UTC, only the portable candidate may accept [CVE-2026-137940](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) for Pillow 13.0.0. The installed build wheel is affected. PyInstaller excludes PIL.ImageMath and PIL._imagingmath. The executable refuses to start if either can be imported, the smoke test requires startup, and the audit also checks the output tree. This exception does not cover running Python from source. Upgrade the locked wheel to a patched release (13.1.0 or later) when available and remove the exception. Other findings, missing results, a reported fix for this advisory or expired exceptions block export. The build also compares the installed distributions (except the pip installer) to the lock before running tests. Test-only wheel hashes cover Linux x86_64 CPython 3.11 and Windows x64 CPython 3.13 only. Recheck all wheel hashes when updating. A weekly lock check is only a notification; it cannot certify a candidate.

### Mac previews

Compare the SHA-256 from the macOS workflow with the output of `shasum -a 256 PhotoAtlas-*.dmg` for the extracted disk image. The Mac jobs check the locked wheels, packaged app, ad hoc signature and disk image integrity. They do not run Windows Defender. An ad hoc signature does not establish a publisher identity. Respect macOS security prompts and organizational policies.
