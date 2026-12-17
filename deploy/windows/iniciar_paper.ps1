# Mantem o paper rodando: se o robo cair, espera 15 s e sobe de novo (como o Restart=always do Linux).
# A tarefa agendada chama este script. Para rodar na mao: powershell -File deploy\windows\iniciar_paper.ps1
$raiz = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $raiz
New-Item -ItemType Directory -Force -Path logs | Out-Null
while ($true) {
    & .\.venv\Scripts\adabot.exe --config config-paper-tsmom.toml rodar *>> logs\saida-paper.txt
    Add-Content logs\saida-paper.txt "$(Get-Date -Format o) robo saiu (codigo $LASTEXITCODE); reiniciando em 15 s"
    Start-Sleep -Seconds 15
}
