# Private Windows build

This is the governed build path for a local private HAVEN bundle. It creates
a clickable `Haven.exe` launcher, a self-contained WinUI native client, and a
minimal Python runtime containing only the standard library plus HAVEN's
tracked source. It does not package household data, credentials, receipts,
model weights, kernels, or a private Hub runtime.

## Build

From the repository root on Windows:

```powershell
.\scripts\build_private_windows.ps1 -SourceCommit <reviewed-full-commit-sha> -Force
```

Review and reconcile the checked-out commit first. SourceCommit must equal HEAD; changed or untracked application inputs fail before replacing any bundle. The builder extracts only the tracked commit into a fresh source stage, compiles from that snapshot, and records the commit in the shipped manifest. Use `-SourceCheckOnly` with the reviewed SHA for a no-build preflight.

The output is `dist\HAVEN-private-win-x64`. The script requires the .NET 8
SDK and Python 3.11 or later. It does not run `pip`, copy `site-packages`, or
read the HAVEN data directory. If Python is installed in a controlled private
runtime, pass its base directory explicitly:

```powershell
.\scripts\build_private_windows.ps1 -SourceCommit <reviewed-full-commit-sha> -PythonHome D:\Path\To\Python -Force
```

Only `python.exe`, `pythonw.exe`, the standard-library `Lib`, and the standard
extension `DLLs` directory are copied. A Hub, model, CUDA, OpenVINO, tokenizer,
adapter, or checkpoint directory is never a valid `PythonHome` input for this
script.

## Open

Double-click `Haven.exe` or `Haven.vbs` in the bundle. The launcher starts
HAVEN's Python Core with `pythonw.exe` and passes the native client through the
existing one-time named-pipe token handoff. No terminal needs to stay open.

`run-haven.bat` is included for a controlled diagnostic launch. Normal users
should use the EXE or VBS entry point. The Core's durable logs remain in the
installation data directory, normally `%USERPROFILE%\.haven`.

## Boundary and verification

Every bundle contains `bundle-manifest.json` with SHA-256 hashes for the exact
files shipped. The builder fails closed if forbidden data-file, key, model, or
private-attachment patterns appear in the output. Review the manifest and the
audience/destination before sharing any bundle. A private build is not a
public release, and signing, interactive hardware/provider proof, and owner
release approval remain separate gates.
