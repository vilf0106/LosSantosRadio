# Changelog

## v1.2.0

- First public release, including playlist expansion, cross-list deduplication, per-track retries and legacy/enhanced GTA directories.
- Preserved the PowerShell 5.1 startup quoting fix.
- Added fully pinned runtime dependencies with SHA-256 checks and wheel-only installation.
- Disabled yt-dlp disk cache and fixed Deno resolution to the application environment.
- Validated remote metadata IDs and output directories, removed invisible filename controls, and prevented overwriting existing files during atomic import.
- Added Windows CI for source tests, actual MP3 conversion and PowerShell startup.
- Added public packaging allowlists, security documentation and third-party notices.
