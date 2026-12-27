# Windows executable and in-app updates

## Distribution goal

A Windows user should download one file, EarthDetail-Windows-x64.exe, double-click it and use the app. No ZIP extraction, Python installation or GitHub browsing should be required for normal releases.

## Update design

The desktop app checks the GitHub Releases API for the latest stable release. It only accepts the project's exact Windows asset name, a bounded file size and GitHub's published SHA-256 digest. The downloaded file is checked for its exact size and SHA-256 digest, and its initial `MZ` header is checked before it is staged. This header check only identifies the expected Windows executable format; it is not an Authenticode signature or publisher verification.

Windows does not allow an application to overwrite its own running executable. EarthDetail therefore stages the new version under the user's LocalAppData folder. The existing shortcut remains usable: when it is opened next time, the old executable hands off to the staged version. The updater never replaces or deletes the executable currently running.

The first implementation offers a manual Check for updates action in the app. Automatic background checks and a restart prompt can be added after the initial release flow is tested.

## Release process

1. Update VERSION and the package version in pyproject.toml together.
2. Push a tag matching the version, for example v0.1.1.
3. GitHub Actions builds a single-file Windows executable and attaches it directly to the GitHub Release.
4. GitHub publishes the release asset's SHA-256 digest, which the in-app updater requires.

Pushes to main also produce a test build artifact, but not a public release.

## Current limitations

- Windows x64 only.
- Updates are offered from stable GitHub Releases, not development builds.
- The first build and update flow must be tested on a real Windows machine.
- The executable is not yet code-signed. Windows SmartScreen may show an unknown-publisher warning; do not bypass warnings unless the executable was obtained from this project's official GitHub Release.
- The app remains an early prototype; the updater does not imply the geospatial feature set is complete.
