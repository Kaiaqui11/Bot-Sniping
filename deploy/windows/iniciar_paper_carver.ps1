# Mantem o paper da tendencia do Carver rodando: se cair, espera 15 s e sobe de novo.
$raiz = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $raiz
$env:PYTHONPATH = Join-Path $raiz "src"
New-Item -ItemType Directory -Force -Path logs | Out-Null
while ($true) {
    & .\.venv\Scripts\python.exe -m carteira_paper rodar *> "logs\saida-paper-carver.txt"
    Add-Content "logs\reinicios-paper-carver.txt" "$(Get-Date -Format o) robo saiu (codigo $LASTEXITCODE); reiniciando em 15 s"
    Start-Sleep -Seconds 15
}
