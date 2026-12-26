param(
    [switch]$SkipZip
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location -Path $RepoRoot

# Keep all pip and PyInstaller caches strictly on E: (avoid filling small C: SSD)
$env:PIP_CACHE_DIR = Join-Path $RepoRoot ".pip_cache"
$env:PYINSTALLER_CONFIG_DIR = Join-Path $RepoRoot ".pyinstaller_cache"

$Py = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$Pip = Join-Path $RepoRoot ".venv\Scripts\pip.exe"

if (-not (Test-Path $Py)) {
    Write-Error "Virtual environment not found at $Py"
    exit 1
}

# Stop any running Presentation_Studio instance so dist\ can be overwritten cleanly
Get-Process -Name "Presentation_Studio" -ErrorAction SilentlyContinue | Stop-Process -Force

# Ensure PyInstaller and pywebview are installed in .venv
$HasPi = & $Py -c "import importlib.util; print(1 if importlib.util.find_spec('PyInstaller') else 0)"
if ($HasPi.Trim() -ne "1") {
    Write-Host "Installing PyInstaller into .venv (cache on E:)..."
    & $Pip install pyinstaller
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

$HasWv = & $Py -c "import importlib.util; print(1 if importlib.util.find_spec('webview') else 0)"
if ($HasWv.Trim() -ne "1") {
    Write-Host "Installing pywebview into .venv (cache on E:)..."
    & $Pip install pywebview
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

# Generate crisp multi-size Windows icon
Write-Host "Generating studio_icon.ico..."
& $Py (Join-Path $RepoRoot "scripts\make_studio_icon.py")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$BuildDir = Join-Path $RepoRoot "build"
$DistDir = Join-Path $RepoRoot "dist"
$OutFolder = Join-Path $DistDir "Presentation_Studio"
$OutExe = Join-Path $OutFolder "Presentation_Studio.exe"
$ExeConfigSrc = Join-Path $RepoRoot "app\Presentation_Studio.exe.config"
$OutZip = Join-Path $DistDir "Presentation_Studio_Windows.zip"

Write-Host "Building standalone native desktop (--onedir --windowed) executable on E:..."
& $Py -m PyInstaller `
    --onedir `
    --windowed `
    --noconfirm `
    --clean `
    --name "Presentation_Studio" `
    --icon (Join-Path $RepoRoot "app\static\studio_icon.ico") `
    --workpath $BuildDir `
    --distpath $DistDir `
    --specpath $BuildDir `
    --add-data "$(Join-Path $RepoRoot 'app\templates');app\templates" `
    --add-data "$(Join-Path $RepoRoot 'app\static');app\static" `
    --add-data "$(Join-Path $RepoRoot 'assets\motion_kit');assets\motion_kit" `
    --add-data "$(Join-Path $RepoRoot 'assets\icons');assets\icons" `
    --add-data "$(Join-Path $RepoRoot 'assets\anim_4k_progress_node.gif');assets" `
    --collect-data pptx `
    --collect-data docx `
    --collect-all webview `
    --collect-all clr_loader `
    --collect-all pythonnet `
    --hidden-import engine.beautiful_templates `
    --hidden-import engine.deck_studio `
    --hidden-import engine.document_studio `
    --hidden-import engine.icon_studio `
    --hidden-import engine.image_studio `
    --hidden-import engine.motion_kit `
    --hidden-import engine.pptx_core `
    --hidden-import engine.qa_audit `
    --hidden-import engine.theme `
    --hidden-import engine.wiki_research `
    --hidden-import pymupdf `
    --exclude-module matplotlib `
    --exclude-module numpy `
    --exclude-module moderngl `
    --exclude-module glcontext `
    --exclude-module scipy `
    --exclude-module tkinter `
    --exclude-module pytest `
    --exclude-module IPython `
    --exclude-module engine.gpu_renderer `
    (Join-Path $RepoRoot "app\desktop_launcher.py")

if ($LASTEXITCODE -ne 0) {
    Write-Error "PyInstaller build failed."
    exit $LASTEXITCODE
}

if (-not (Test-Path $OutExe)) {
    Write-Error "Expected executable not found at $OutExe"
    exit 1
}

if (Test-Path $ExeConfigSrc) {
    Copy-Item -Path $ExeConfigSrc -Destination (Join-Path $OutFolder "Presentation_Studio.exe.config") -Force
}

$SizeBytes = (Get-ChildItem -Path $OutFolder -Recurse -File | Measure-Object -Property Length -Sum).Sum
$SizeMB = [Math]::Round($SizeBytes / 1MB, 2)
Write-Host ""
Write-Host "Built executable: $OutExe"
Write-Host "Folder size: $SizeMB MB"

if (-not $SkipZip) {
    Write-Host "Packaging GitHub Release zip: $OutZip"
    if (Test-Path $OutZip) { Remove-Item -Force $OutZip }
    Compress-Archive -Path $OutFolder -DestinationPath $OutZip -Force
    $ZipMB = [Math]::Round((Get-Item $OutZip).Length / 1MB, 2)
    Write-Host "Zip size: $ZipMB MB"
}
