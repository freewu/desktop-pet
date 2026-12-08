Set-Location -Path $PSScriptRoot
$pythonw = (Get-Command pythonw.exe -ErrorAction SilentlyContinue)
if (-not $pythonw) {
    Write-Host "找不到 pythonw，请先安装 Python 3.10+ 并加入 PATH。" -ForegroundColor Red
    exit 1
}
Start-Process -FilePath $pythonw.Source -ArgumentList "`"$PSScriptRoot\main.py`"" -WorkingDirectory $PSScriptRoot
