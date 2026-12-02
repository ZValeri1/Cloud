param([int]$Replicas = 3)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

$Port = if ($env:NGINX_PORT) { $env:NGINX_PORT } else { 8080 }

docker compose up -d --scale "web=$Replicas"
if ($LASTEXITCODE -ne 0) { throw "docker compose up завершился с ошибкой" }
docker compose restart nginx
docker compose ps

Write-Host ""
Write-Host ">>> 6 запросов к /greeting: контейнер меняется по кругу, а id растёт подряд (счётчик общий, в Redis):"
Start-Sleep -Seconds 2
1..6 | ForEach-Object {
    $r = Invoke-WebRequest "http://localhost:$Port/greeting?name=Docker" -UseBasicParsing
    $j = $r.Content | ConvertFrom-Json
    $served = ($r.Headers["X-Served-By"] -join "")
    "{0}  контейнер={1}  id={2}  {3}" -f $_, $served, $j.id, $j.content
}
