$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
try {
    $venv = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $venv)) {
        $candidates = @(
            (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'),
            (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe')
        )
        $python = $null
        foreach ($candidate in $candidates) {
            if (Test-Path -LiteralPath $candidate) { $python = $candidate; break }
        }
        if (-not $python) {
            foreach ($name in @('py.exe', 'python.exe')) {
                $cmd = Get-Command $name -ErrorAction SilentlyContinue
                if ($cmd) {
                    & $cmd.Source (Join-Path $PSScriptRoot 'check_dependencies.py') --python-only 2>$null
                    if ($LASTEXITCODE -eq 0) { $python = $cmd.Source; break }
                }
            }
        }
        if (-not $python) {
            if (-not (Get-Command winget.exe -ErrorAction SilentlyContinue)) {
                throw 'Install Python 3.12 from https://www.python.org/downloads/windows/ (include Tcl/Tk), then run Start.bat again.'
            }
            Write-Host 'Installing Python 3.12 for the current Windows user...'
            & winget.exe install --id Python.Python.3.12 --exact --scope user --accept-package-agreements --accept-source-agreements
            if ($LASTEXITCODE -ne 0) { throw 'Python installation failed. Install Python 3.12 manually and retry.' }
            $python = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'
            if (-not (Test-Path -LiteralPath $python)) { throw 'Python was installed in a custom location. Reopen Start.bat or install Python 3.12 in the default user directory.' }
        }
        & $python -m venv (Join-Path $PSScriptRoot '.venv')
        if ($LASTEXITCODE -ne 0) { throw 'Could not create Python environment. Extract the ZIP into a writable folder.' }
    }
    $marker = Join-Path $PSScriptRoot '.venv\radio-ready-v1.2'
    if (-not (Test-Path -LiteralPath $marker)) {
        Write-Host 'Installing YouTube downloader, MP3 converter and JavaScript runtime...'
        & $venv -m pip install --disable-pip-version-check --require-hashes --only-binary=:all: -r (Join-Path $PSScriptRoot 'requirements.txt')
        if ($LASTEXITCODE -ne 0) { throw 'Dependency download failed. Check your internet connection and retry.' }
        & $venv (Join-Path $PSScriptRoot 'check_dependencies.py')
        if ($LASTEXITCODE -ne 0) { throw 'Dependency check failed.' }
        New-Item -ItemType File -Path $marker -Force | Out-Null
    }
    $env:PATH = (Join-Path $PSScriptRoot '.venv\Scripts') + ';' + $env:PATH
    & $venv (Join-Path $PSScriptRoot 'app.pyw')
    if ($LASTEXITCODE -ne 0) { throw 'The application stopped unexpectedly. Copy the error above when reporting the issue.' }
} catch {
    Write-Host $_ -ForegroundColor Red
    exit 1
}
