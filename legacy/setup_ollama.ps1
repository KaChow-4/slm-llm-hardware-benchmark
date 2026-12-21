# setup_ollama.ps1 - install Ollama (if missing) and record this computer's hardware.
# Run in PowerShell:  powershell -ExecutionPolicy Bypass -File .\setup_ollama.ps1
# Writes hardware_<COMPUTERNAME>.json next to this script so each test machine has a record.

# 1. Install Ollama if it isn't already on PATH
if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
    Write-Host "Ollama not found - installing..." -ForegroundColor Yellow
    irm https://ollama.com/install.ps1 | iex
    $env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" +
                [Environment]::GetEnvironmentVariable("Path","User")
} else {
    Write-Host "Ollama already installed." -ForegroundColor Green
}
$ollamaVersion = (& ollama --version) 2>&1 | Out-String

# 2. Hardware inventory
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$ramGB = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)
$gpus = Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name }

$nvidia = $null
if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) {
    $q = "name,memory.total,driver_version,compute_cap"
    $nvidia = (& nvidia-smi --query-gpu=$q --format=csv,noheader) -join "; "
}

$info = [ordered]@{
    computer      = $env:COMPUTERNAME
    collected_at  = (Get-Date).ToString("s")
    os            = (Get-CimInstance Win32_OperatingSystem).Caption
    cpu           = $cpu.Name.Trim()
    cpu_cores     = $cpu.NumberOfCores
    cpu_threads   = $cpu.NumberOfLogicalProcessors
    ram_gb        = $ramGB
    gpus          = $gpus
    nvidia_smi    = $nvidia   # name, VRAM, driver, compute capability
    ollama        = $ollamaVersion.Trim()
}

$out = Join-Path $PSScriptRoot "hardware_$($env:COMPUTERNAME).json"
$info | ConvertTo-Json | Set-Content $out
Write-Host "`n===== Hardware summary =====" -ForegroundColor Cyan
$info | Format-List
Write-Host "Saved to $out"
Write-Host "`nOllama GPU support needs NVIDIA compute capability 5.0+ and driver 550+ (570+ for CC 5.0-6.2)."
