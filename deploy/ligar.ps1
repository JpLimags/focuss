# Liga o Focuss neste PC e o túnel https. Rode uns 10 minutos antes de usar:
#   powershell -ExecutionPolicy Bypass -File deploy\ligar.ps1
Set-Location (Split-Path $PSScriptRoot)
$tailscale = "C:\Program Files\Tailscale\tailscale.exe"
$compose = "-f", "compose.yaml", "-f", "compose.gpu.yaml", "-f", "compose.tunel.yaml"

docker info *> $null
if ($LASTEXITCODE -ne 0) {
    "Abrindo o Docker Desktop..."
    Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe"
    for ($i = 0; $i -lt 60 -and $LASTEXITCODE -ne 0; $i++) { Start-Sleep 5; docker info *> $null }
    if ($LASTEXITCODE -ne 0) { "O Docker não abriu. Abra o Docker Desktop e tente de novo."; exit 1 }
}

"Subindo os containers..."
docker compose @compose up -d --build --quiet-pull
if ($LASTEXITCODE -ne 0) { "Os containers não subiram (veja a mensagem acima)."; exit 1 }

"Aquecendo a IA (uns 3 minutos)..."
docker compose @compose exec -T api python -m focuss.rag.aquecer
if ($LASTEXITCODE -ne 0) { "A IA não respondeu. Veja: docker compose logs ollama"; exit 1 }

& $tailscale funnel --bg --yes 8000
"Pronto. Não deixe o PC suspender. Para tirar do ar: deploy\desligar.ps1"
