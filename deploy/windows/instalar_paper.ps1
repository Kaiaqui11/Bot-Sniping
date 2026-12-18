# Instala o robo em modo PAPER (sem ordens reais, sem chave de API) neste computador Windows.
# Uso (PowerShell, dentro da pasta do codigo):
#   powershell -ExecutionPolicy Bypass -File deploy\windows\instalar_paper.ps1
$ErrorActionPreference = "Stop"
$raiz = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $raiz

$py = $null
foreach ($c in @("py -3.13", "py -3.12", "py -3.11", "python")) {
    try {
        $v = & cmd /c "$c -c ""import sys; print(sys.version_info >= (3, 11))""" 2>$null
        if ($v -eq "True") { $py = $c; break }
    } catch {}
}
if (-not $py) {
    Write-Host "Python 3.11 ou mais novo nao encontrado. Instale com:  winget install Python.Python.3.12"
    exit 1
}
Write-Host "Usando: $py"
if (-not (Test-Path ".venv")) { cmd /c "$py -m venv .venv" }
& .\.venv\Scripts\python.exe -m pip install --upgrade pip | Out-Null
& .\.venv\Scripts\python.exe -m pip install -e ".[dev]"
& .\.venv\Scripts\python.exe -m pytest -q
if ($LASTEXITCODE -ne 0) { Write-Host "Os testes falharam: nao inicie o robo."; exit 1 }
New-Item -ItemType Directory -Force -Path data, logs | Out-Null
& .\.venv\Scripts\adabot.exe --config config-paper-tsmom.toml verificar-par
Write-Host ""
Write-Host "Instalado. Para deixar rodando 24h (inicia sozinho quando voce entra no Windows):"
Write-Host "  powershell -ExecutionPolicy Bypass -File deploy\windows\registrar_tarefa.ps1"
