# Mantem o paper rodando: se o robo cair, espera 15 s e sobe de novo (como o Restart=always do Linux).
# A tarefa agendada chama este script. Para rodar na mao: powershell -File deploy\windows\iniciar_paper.ps1
# Segundo paper: -Config config-paper-tsmom-25r.toml -Saida saida-paper-tsmom-25r.txt
param([string]$Config = "config-paper-tsmom.toml", [string]$Saida = "saida-paper.txt")
$raiz = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $raiz
New-Item -ItemType Directory -Force -Path logs | Out-Null
while ($true) {
    & .\.venv\Scripts\adabot.exe --config $Config rodar *>> "logs\$Saida"
    Add-Content "logs\$Saida" "$(Get-Date -Format o) robo saiu (codigo $LASTEXITCODE); reiniciando em 15 s"
    Start-Sleep -Seconds 15
}
