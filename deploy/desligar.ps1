# Tira o Focuss da internet e para os containers (contas e materiais continuam guardados).
#   powershell -ExecutionPolicy Bypass -File deploy\desligar.ps1
Set-Location (Split-Path $PSScriptRoot)
& "C:\Program Files\Tailscale\tailscale.exe" funnel --https=443 off
docker compose -f compose.yaml -f compose.gpu.yaml -f compose.tunel.yaml down
"Focuss desligado."
