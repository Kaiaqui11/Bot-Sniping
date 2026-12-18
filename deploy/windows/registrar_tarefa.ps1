# Cria a tarefa (padrao "adabot-paper") no Agendador de Tarefas: sobe o paper quando voce entra no Windows,
# sem janela, e reinicia se parar. Nao precisa de administrador.
# Para remover: Unregister-ScheduledTask -TaskName <nome> -Confirm:$false
# Segundo paper (entrada D1-TSMOM com alvo fixo de 2,5R):
#   registrar_tarefa.ps1 -Nome adabot-paper-tsmom-25r -Config config-paper-tsmom-25r.toml -Saida saida-paper-tsmom-25r.txt
# Terceiro paper (rompimento diario com alvo de 2,5R):
#   registrar_tarefa.ps1 -Nome adabot-paper-d1-25r -Config config-paper-d1-25r.toml -Saida saida-paper-d1-25r.txt
# Quarto paper (volume anormal 4h, swing ate 5 dias, 19 pares):
#   registrar_tarefa.ps1 -Nome adabot-paper-vol4h -Config config-paper-vol4h.toml -Saida saida-paper-vol4h.txt
param([string]$Nome = "adabot-paper", [string]$Config = "config-paper-tsmom.toml",
      [string]$Saida = "saida-paper.txt")
$ErrorActionPreference = "Stop"
$script = Join-Path $PSScriptRoot "iniciar_paper.ps1"
# conhost --headless: sem janela nenhuma. Com "powershell -WindowStyle Hidden" o Windows 11 abria as tarefas numa
# janela do Windows Terminal, e fechar essa janela derrubava todos os papers (codigo 0xC000013A, 18/12/2026).
# Atencao: Stop-ScheduledTask NAO encerra o robo iniciado assim; para parar de verdade, encerre tambem o processo
# python do robo (ou use `adabot pausar` para so pausar entradas).
$acao = New-ScheduledTaskAction -Execute "conhost.exe" `
    -Argument "--headless powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$script`" -Config $Config -Saida $Saida"
$gatilho = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$ajustes = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -StartWhenAvailable -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit (New-TimeSpan -Seconds 0) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $Nome -Action $acao -Trigger $gatilho -Settings $ajustes `
    -Description "Paper trading $Config (sem ordens reais)" -Force | Out-Null
Start-ScheduledTask -TaskName $Nome
Write-Host "Tarefa $Nome criada e iniciada. Confira em 1 minuto com:"
Write-Host "  .\.venv\Scripts\adabot.exe --config $Config status"
Write-Host ""
Write-Host "IMPORTANTE: o computador nao pode dormir. Desative a suspensao na tomada com:"
Write-Host "  powercfg /change standby-timeout-ac 0"
Write-Host "  powercfg /change hibernate-timeout-ac 0"
