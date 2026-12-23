# Desktop distribution

The intended first public test build is a Windows x64 portable folder distributed as a ZIP containing `EarthDetail.exe` and its bundled runtime. Users should not need Python installed. A later installer can be added if the portable build proves reliable.

## Build locally

Run PowerShell from the repository root:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\packaging\build_windows.ps1
```

The build output is `dist/EarthDetail/EarthDetail.exe`. The folder must be distributed as a whole; the executable depends on bundled Qt and Python runtime files.

## Build through GitHub Actions

Open Actions → Windows desktop build → Run workflow. The ZIP is attached as a workflow artifact. Pushing a version tag also triggers a build.

## Current limitation

The first desktop shell validates local GeoJSON and saves a Markdown report. It is an early test harness, not yet the complete map-based enrichment application. Signing, installer UX, map review, data connectors and compatibility tests remain future milestones.
