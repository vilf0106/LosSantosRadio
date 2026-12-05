# Third-party components

The published Windows setup ZIP contains this project's source and scripts.
It does not redistribute Python, FFmpeg, Deno, or dependency wheels. Startup
installs pinned, SHA-256 verified wheels from the Python package index.
The MIT license applies only to original Los Santos Radio code.

Runtime components retain their own licenses:

- yt-dlp: Unlicense (some embedded components have additional notices).
- yt-dlp-ejs: Unlicense; see the installed distribution for component notices.
- imageio-ffmpeg: BSD-2-Clause for the wrapper. Its FFmpeg executables have
  separate LGPL/GPL terms determined by the specific build.
- FFmpeg: https://ffmpeg.org/legal.html ; see the installed executable's `-L`
  and `-buildconf` output for exact build/license information.
- Deno: MIT; includes third-party components with their own notices.
- Python: PSF License; tkinter also includes Tcl/Tk licenses.
- Other Python dependencies: license metadata and bundled notices are in
  `.venv/Lib/site-packages/<distribution>.dist-info/` on Windows.

`Build-EXE.bat` is an optional local development tool. Locally building an EXE
does not by itself satisfy third-party redistribution obligations. Before
redistributing a frozen build, preserve dependency notices and comply with the
corresponding-source obligations for all included GPL/LGPL components. This
repository's official setup release avoids bundling those binaries.
