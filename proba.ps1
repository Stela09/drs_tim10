# Upotreba iz korena projekta: .\proba.ps1
param([ValidateSet("test", "seed", "stop", "logs")][string]$Action = "test")
$ErrorActionPreference = "Stop"
$files = @("-p", "drs-proba", "-f", "compose.db.yml", "-f", "compose.engine.yml", "-f", "compose.client.yml")
function Invoke-DrsCompose {
    docker compose @files @args
    if ($LASTEXITCODE -ne 0) { throw "Docker Compose je prijavio gresku. Pregledaj .\proba.ps1 logs" }
}
Push-Location $PSScriptRoot
try {
    switch ($Action) {
        "test" {
            Invoke-DrsCompose config --quiet
            Invoke-DrsCompose up -d --build --wait
            Invoke-DrsCompose ps
            Invoke-DrsCompose exec -T engine python -m tests.docker_check
            $url = "http://127.0.0.1:15173"
            $page = Invoke-WebRequest -UseBasicParsing -Uri "$url/login" -TimeoutSec 8
            if ($page.Content -notmatch 'id="root"') { throw "Frontend nije dostupan." }
            $s = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:15000/socket.io/?EIO=4&transport=polling" -Headers @{Origin=$url} -TimeoutSec 8
            if ($s.Content -notmatch '"sid"' -or $s.Headers['Access-Control-Allow-Origin'] -ne $url) {
                throw "Proveri Socket.IO i CORS."
            }
            Write-Host "OK - frontend i Socket.IO preko portova racunara"
            Write-Host "Prijava: $url/login"
        }
        "seed" { Invoke-DrsCompose exec -T engine python seed.py }
        "stop" { Invoke-DrsCompose stop }
        "logs" { Invoke-DrsCompose logs --tail 30 }
    }
} finally {
    Pop-Location
}
