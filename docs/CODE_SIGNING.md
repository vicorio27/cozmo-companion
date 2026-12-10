# Code signing policy

**Free code signing provided by [SignPath.io](https://signpath.io/), certificate by [SignPath Foundation](https://signpath.org/).**

## What is signed

Only one artifact is signed: **`CozmoCompanionSetup.exe`**, the Windows setup launcher.
It is built exclusively from this repository's own source code
(`installer/CozmoSetup.cs`, compiled by `installer/build-exe.ps1`) by the GitHub Actions
workflow [`.github/workflows/build-and-sign.yml`](../.github/workflows/build-and-sign.yml)
on a GitHub-hosted `windows-latest` runner. Binaries built locally on a maintainer's
machine are never submitted for signing.

The signed artifact is downloaded by the workflow, published as a workflow artifact, and
attached to the corresponding GitHub Release. The signing request is submitted through
SignPath's GitHub trusted-build-system integration with origin verification enabled, so
the signature is cryptographically tied to the exact repository, branch/tag and workflow
run that produced the binary.

Every release-signing request requires **manual approval** by the project maintainer
under the SignPath Foundation `release-signing` policy before the certificate is applied.

## Team roles

- **Maintainer, committer, reviewer and signing approver:** 
  [vicorio27](https://github.com/vicorio27) (repository owner)

Project membership follows the repository owner's GitHub permissions; only the owner can
approve signing requests.

## Verify a signed download

```powershell
Get-AuthenticodeSignature .\CozmoCompanionSetup.exe | Format-List Status, SignerCertificate
signtool verify /pa .\CozmoCompanionSetup.exe   # /pa requires a trusted chain (Foundation cert)
```

A correctly signed release shows **SignPath Foundation** as the certificate issuer/owner
and a valid signature status, which also removes the Windows SmartScreen
"unknown publisher" warning.

## Privacy policy

This program will not transfer any information to other networked systems unless
specifically requested by the user or the person installing or operating it.

Notes on components and optional features:

- Cozmo Companion runs **fully locally** on the user's PC: the web panel, voice
  recognition (Vosk) and face samples never leave the machine.
- The optional AI chat talks to a **local Ollama server** installed and run by the user
  on their own machine; nothing is sent to a cloud AI by this program.
- An optional webhook (`COZMO_WEBHOOK_URL`) posts life-log events **only** if the user
  explicitly configures it with their own endpoint URL.
- There is no telemetry, analytics or advertising in this program or its installer.

## Contact

Questions about signing or a signed download: please open an issue on
[GitHub](https://github.com/vicorio27/cozmo-companion/issues).
