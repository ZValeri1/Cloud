param([switch]$Volumes)
Set-Location (Join-Path $PSScriptRoot "..")

docker rm -f lab1-web 2>$null | Out-Null
if ($Volumes) { docker compose down -v } else { docker compose down }
