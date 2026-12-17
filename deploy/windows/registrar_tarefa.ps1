# Cria a tarefa "adabot-paper" no Agendador de Tarefas: sobe o paper quando voce entra no Windows,
# sem janela, e reinicia se parar. Nao precisa de administrador.
# Para remover: Unregister-ScheduledTask -TaskName adabot-paper -Confirm:$false
$ErrorActionPreference = "Stop"
$script = Join-Path $PSScriptRoot "iniciar_paper.ps1"
$acao = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$script`""
$gatilho = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$ajustes = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -StartWhenAvailable -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit (New-TimeSpan -Seconds 0) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName "adabot-paper" -Action $acao -Trigger $gatilho -Settings $ajustes `
    -Description "Paper trading D1-TSMOM (sem ordens reais)" -Force | Out-Null
Start-ScheduledTask -TaskName "adabot-paper"
Write-Host "Tarefa criada e iniciada. Confira em 1 minuto com:"
Write-Host "  .\.venv\Scripts\adabot.exe --config config-paper-tsmom.toml status"
Write-Host ""
Write-Host "IMPORTANTE: o computador nao pode dormir. Desative a suspensao na tomada com:"
Write-Host "  powercfg /change standby-timeout-ac 0"
Write-Host "  powercfg /change hibernate-timeout-ac 0"
