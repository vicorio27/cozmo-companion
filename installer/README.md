# Windows installer builds

| File | What it is |
|---|---|
| `CozmoSetup.cs` | Source of the setup launcher (console + confirm dialog). Auditable, no obfuscation. |
| `build-exe.ps1` | Compiles `CozmoSetup.cs` into `CozmoCompanionSetup.exe` at the repo root using the .NET Framework compiler that ships with Windows. |
| `CozmoCompanion.iss` | Inno Setup script to build a distributable `CozmoCompanionSetup-<version>.exe` for GitHub Releases. |

## Build the launcher (no extra tooling)

```powershell
.\installer\build-exe.ps1
```

The resulting `CozmoCompanionSetup.exe` must sit **next to `install.py`** (repo root). Double-clicking it asks for confirmation, ensures Python 3.10+ exists (via winget if needed), then runs `install.py --yes`, which installs everything and launches the panel.

## Build a signed release installer (optional)

1. Install [Inno Setup](https://jrsoftware.org/isdl.php).
2. Run `ISCC.exe installer\CozmoCompanion.iss` → `installer\Output\CozmoCompanionSetup-<version>.exe`.
3. Sign it (removes the SmartScreen warning): `signtool sign /fd SHA256 /a <file>` with a code-signing certificate (or Azure Trusted Signing).

Unsigned builds still work after *More info → Run anyway* on first launch.
