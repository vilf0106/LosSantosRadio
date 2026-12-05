"""Run checks from a file so PowerShell never has to quote Python source."""
import os
import subprocess
import sys
from pathlib import Path


def main():
    if sys.version_info < (3, 10):
        raise RuntimeError('Python 3.10 or later is required.')
    import tkinter  # noqa: F401
    if '--python-only' in sys.argv:
        return
    import yt_dlp  # noqa: F401
    import imageio_ffmpeg
    subprocess.run(
        [imageio_ffmpeg.get_ffmpeg_exe(), '-version'],
        check=True, capture_output=True, timeout=30,
    )
    deno = Path(sys.executable).parent / ('deno.exe' if os.name == 'nt' else 'deno')
    subprocess.run([str(deno), '--version'], check=True, capture_output=True, timeout=30)
    print('Dependency checks passed.')


if __name__ == '__main__':
    main()
