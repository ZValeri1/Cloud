param([int]$Port = 8000)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

$Image = "lab1-web:1.0"
$Name  = "lab1-web"

Write-Host ">>> docker build -t $Image ."
docker build -t $Image .
if ($LASTEXITCODE -ne 0) { throw "docker build завершился с ошибкой" }

Write-Host ">>> удаляем старый контейнер $Name (если был)"
docker rm -f $Name 2>$null | Out-Null

Write-Host ">>> docker run -d --name $Name -p ${Port}:8000 $Image"
docker run -d --name $Name -p "${Port}:8000" -e APP_VERSION=1.0.0 $Image
if ($LASTEXITCODE -ne 0) { throw "docker run завершился с ошибкой" }

docker ps --filter "name=$Name"
Write-Host ""
Write-Host "Готово: http://localhost:$Port  |  API: http://localhost:$Port/greeting?name=Docker"
Write-Host "Логи:   docker logs -f $Name"
