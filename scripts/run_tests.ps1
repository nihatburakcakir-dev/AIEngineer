# Run tests helper
# Checks for python and runs pytest if available. Does not install Python.
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    Write-Output "Python bulunamadı. Lütfen Python 3.10+ yükleyin ve PATH'e ekleyin."
    exit 1
}
Write-Output "Python bulundu: $($python.Path)"
# Prefer virtualenv if present
if (Test-Path ".venv\Scripts\Activate") {
    Write-Output "Sanal ortam bulunuyor. Lütfen önce .\.venv\Scripts\Activate çalıştırın veya devam etmek için Enter'a basın."
    Read-Host -Prompt "Devam etmek için Enter'a basın"
}
Write-Output "pytest kuruluyor (gerekirse)..."
python -m pip install --user pytest | Out-Null
Write-Output "pytest çalıştırılıyor..."
python -m pytest -q
