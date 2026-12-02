$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

docker compose up -d --build
if ($LASTEXITCODE -ne 0) { throw "docker compose up завершился с ошибкой" }
docker compose ps

$Port = if ($env:NGINX_PORT) { $env:NGINX_PORT } else { 8080 }
Write-Host ""
Write-Host "Готово: http://localhost:$Port"
Write-Host "Логи:   docker compose logs -f"
