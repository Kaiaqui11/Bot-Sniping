# Cria e inicia SO a tarefa "adabot-paper-opcoes" (quinto paper). Nao toca nas tarefas dos outros papers.
# Nao precisa de administrador. Para remover: Unregister-ScheduledTask -TaskName adabot-paper-opcoes
# (e encerrar o processo python com "opcoes_paper" na linha de comando).
$ErrorActionPreference = "Stop"
$nome = "adabot-paper-opcoes"
if (Get-ScheduledTask -TaskName $nome -ErrorAction SilentlyContinue) { Write-Host "A tarefa $nome ja existe."; exit 1 }
$script = Join-Path $PSScriptRoot "iniciar_paper_opcoes.ps1"
$acao = New-ScheduledTaskAction -Execute "conhost.exe" `
    -Argument "--headless powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$script`""
$gatilho = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$ajustes = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -StartWhenAvailable -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit (New-TimeSpan -Seconds 0) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $nome -Action $acao -Trigger $gatilho -Settings $ajustes `
    -Description "Paper da venda semanal de opcoes BTC/ETH (dinheiro ficticio, sem ordens reais)" | Out-Null
Start-ScheduledTask -TaskName $nome
Write-Host "Tarefa $nome criada e iniciada."
