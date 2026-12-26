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
