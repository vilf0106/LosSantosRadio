"""Create the source startup release from an explicit, reviewed allowlist."""
import hashlib
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = [
    'app.pyw', 'engine.py', 'Start.bat', 'Start.ps1', 'check_dependencies.py',
    'Update.bat', 'Build-EXE.bat', 'requirements.txt', 'requirements.in',
    'README.md', 'LICENSE', 'SECURITY.md', 'THIRD_PARTY_NOTICES.md', 'CHANGELOG.md',
    'tests/test_engine.py', 'tests/test_queue.py', 'scripts/package_release.py',
]
FORBIDDEN = re.compile(r'(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)')


def main():
    release = ROOT / 'release'
    release.mkdir(exist_ok=True)
    output = release / 'LosSantosRadio-Windows-Setup-v1.2.0.zip'
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name in FILES:
            raw = (ROOT / name).read_bytes()
            if FORBIDDEN.search(raw.decode('utf-8')):
                raise RuntimeError(f'Potential credential found in {name}; publication stopped.')
            info = zipfile.ZipInfo('LosSantosRadio/' + name, date_time=(2026, 12, 5, 0, 0, 0))
            info.external_attr = 0o644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, raw)
    with zipfile.ZipFile(output) as archive:
        if archive.testzip() is not None or len(archive.namelist()) != len(FILES):
            raise RuntimeError('Release ZIP integrity check failed.')
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    (release / 'SHA256SUMS.txt').write_text(f'{digest}  {output.name}\n', encoding='ascii')
    print(f'Verified {len(FILES)} source files; no runtime, settings, cookies or audio bundled.')
    print(f'{digest}  {output.name}')


if __name__ == '__main__':
    main()
