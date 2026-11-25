$ErrorActionPreference = 'Stop'
$webRoot = Split-Path -Parent $PSScriptRoot
$pythonPath = Join-Path $webRoot '.venv-final\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) { throw 'No existe .venv-final en este proyecto.' }
if ((Get-TimeZone).Id -ne 'SA Pacific Standard Time') { throw 'Configura la zona horaria de Lima antes de instalar estas tareas.' }
$account = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $account -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 15) -ExecutionTimeLimit (New-TimeSpan -Hours 1)
$definitions = @(
    @{ Name='SmartFit-Integrador2-Predicciones'; Mode='weekly'; Trigger=(New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At '03:00') },
    @{ Name='SmartFit-Integrador2-Comprobaciones'; Mode='outcomes'; Trigger=(New-ScheduledTaskTrigger -Daily -At '03:30') }
)
foreach ($definition in $definitions) {
    $action = New-ScheduledTaskAction -Execute $pythonPath -Argument ('manage.py ml_automatizar --mode ' + $definition.Mode) -WorkingDirectory $webRoot
    $task = New-ScheduledTask -Action $action -Trigger $definition.Trigger -Settings $settings -Principal $principal -Description 'Proyecto académico Smart Fit. Datos simulados completos; horarios de Lima.'
    Register-ScheduledTask -TaskName $definition.Name -InputObject $task -Force | Select-Object TaskName,State
}
