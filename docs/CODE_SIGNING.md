# Code signing policy

## Current status: NOT trusted-signed (December 2026)

`CozmoCompanionSetup.exe` is currently **self-signed for integrity only**
(`CN=Cozmo Companion Open Source`): the signature proves the file has not changed
since we signed it, but Windows does **not** trust the issuer, so SmartScreen shows
an "unknown publisher" warning on first run.

We applied to [SignPath Foundation](https://signpath.org/) for free trusted code
signing and **the application was rejected**. Until a trusted-signing route is
configured (Azure Trusted Signing, a commercial OV certificate, or a future
SignPath application), the recommended Windows installer is the plain-text
**`install-windows.ps1`** (see the README install section). The EXE remains
available as an alternative — this page describes exactly what to expect from it.

## What happens when you run the EXE

1. **SmartScreen blue window** — *"Windows protected your PC"*. This is expected
   for a self-signed download. Click **More info → Run anyway**, only if you
   downloaded it from this project's GitHub releases. The launcher source is
   auditable in [`installer/CozmoSetup.cs`](../installer/CozmoSetup.cs).
2. **Placement check** — the EXE must sit next to `install.py` in the unzipped
   project folder; run from Downloads alone it errors out saying so.
3. **Confirmation dialog** listing everything that will be installed, then a
   console window runs the installation (Python via winget if missing — a
   Windows UAC prompt may appear — dependencies, animations, Vosk voice model,
   Ollama + phi3), and opens the panel.

## Verify integrity of a download

```powershell
Get-AuthenticodeSignature .\CozmoCompanionSetup.exe | Format-List Status, SignerCertificate
```

A self-signed build reports `UnknownError` ("root certificate not trusted") with
signer `CN=Cozmo Companion Open Source`. That confirms *integrity* (unchanged
since signing), not publisher trust. `signtool verify /pa` requires a trusted
chain and will fail until a trusted certificate is configured.

## What is (not) signed

- No binary is currently submitted to a trusted signing service.
  [`.github/workflows/build-and-sign.yml`](../.github/workflows/build-and-sign.yml)
  still compiles the launcher from source in CI and its SignPath steps stay
  dormant (no secrets configured) for a future re-application or Azure route.
- The local self-signed builds in the repo root / release assets are signed with
  `installer/sign-exe.ps1` using a self-signed certificate whose private key
  never leaves the maintainer's machine. See
  [`installer/SIGNING.md`](../installer/SIGNING.md) for all routes.

## Team roles

- **Maintainer:** [vicorio27](https://github.com/vicorio27) (repository owner, sole maintainer)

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
