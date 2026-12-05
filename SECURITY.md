# Security

## Supported versions

Use the latest tagged release. Older startup/playlist prototypes are not supported.

## Controls

- GUI inputs are restricted to recognized YouTube hosts and normalized to fixed HTTPS video/playlist URLs. Playlist video IDs and downloaded metadata IDs are checked before path use.
- Titles have Windows-special and invisible control characters removed. MP3 import stays in the user-selected directory, stages a complete file first and does not replace existing filenames.
- Subprocesses use argument arrays, not shell interpolation of links or titles. Deno is resolved from the application's environment rather than arbitrary PATH fallback.
- TLS verification remains enabled. Startup installs exact dependency versions with SHA-256 hash verification and wheel-only installation.
- Browser cookies are off by default and not persisted by application settings. yt-dlp's cache is disabled.
- No application server, telemetry, token storage, automatic GitHub access or update executable download is implemented.
- Public source and release ZIP contents use an explicit allowlist. Virtual environments, settings, cookies, logs and audio are excluded.
- CI uses read-only repository permissions, commit-pinned checkout/setup actions, no repository secrets, and never executes untrusted pull request code with write credentials.

## Review scope and limits

Before the first public release, the application and startup scripts received an independent source review, targeted hardening and regression tests. No exploitable source issue was validated in that review. The Codex Security skill's managed-scan reference files were unavailable; this is **not** a completed managed Codex Security scan or antivirus certification.

Dependency advisory audit results and Windows CI status are recorded in the release notes. A clean advisory result only covers known records returned at audit time, not unknown issues or every native FFmpeg/Deno component. Windows launch/transcode tests do not establish that every YouTube video, browser cookie store, or GTA installation works.

FFmpeg decodes network-originated media; Python, Deno, FFmpeg and yt-dlp remain trusted dependencies. Use current releases and only opt into cookies when necessary. The software runs as your normal user; administrative privileges are not required. Never disable antivirus or TLS verification to run it. Unsigned local builds may trigger SmartScreen; do not bypass warnings for unverified files.

## Reporting

For suspected vulnerabilities, use GitHub's private vulnerability reporting if available on this repository. Do not put cookies, tokens, private URLs or personal documents in public issues. For ordinary bugs, a public issue with sanitized logs is appropriate.
