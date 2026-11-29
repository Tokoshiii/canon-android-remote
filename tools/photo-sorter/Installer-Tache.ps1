# Installe la tache planifiee "Photo Sorter - carte SD".
# Elle lance Photo_Sorter.exe --auto a chaque fois qu'un disque (carte SD, cle USB...)
# est connecte. Le programme se ferme tout seul s'il n'y a pas de dossier DCIM.

$ErrorActionPreference = "Stop"
$TaskName = "Photo Sorter - carte SD"
$Exe = Join-Path $PSScriptRoot "Photo_Sorter.exe"

if (-not (Test-Path $Exe)) {
    Write-Host "Photo_Sorter.exe est introuvable dans ce dossier :" -ForegroundColor Red
    Write-Host "  $PSScriptRoot"
    Write-Host "Placez ce script dans le même dossier que Photo_Sorter.exe."
    exit 1
}

# Journal d'evenements utilise comme declencheur (actif par defaut sur Windows 10 et 11)
$LogName = "Microsoft-Windows-Partition/Diagnostic"
$log = Get-WinEvent -ListLog $LogName -ErrorAction SilentlyContinue
if (-not $log) {
    Write-Host "Le journal '$LogName' n'existe pas sur ce PC : la tâche ne pourra pas se déclencher." -ForegroundColor Red
    exit 1
}
if (-not $log.IsEnabled) {
    Write-Host "Le journal '$LogName' est désactivé, activation..." -ForegroundColor Yellow
    try {
        $log.IsEnabled = $true
        $log.SaveChanges()
    } catch {
        Write-Host "Impossible de l'activer sans droits administrateur. Relancez Installer.bat avec clic droit > Exécuter en tant qu'administrateur." -ForegroundColor Red
        exit 1
    }
}

# Declencheur : evenement 1006 = un disque vient d'etre connecte (ou retire)
$cls = Get-CimClass -ClassName MSFT_TaskEventTrigger -Namespace Root/Microsoft/Windows/TaskScheduler
$trigger = New-CimInstance -CimClass $cls -ClientOnly
$trigger.Enabled = $true
$trigger.Subscription = @"
<QueryList><Query Id="0" Path="$LogName"><Select Path="$LogName">*[System[EventID=1006]]</Select></Query></QueryList>
"@

$action = New-ScheduledTaskAction -Execute $Exe -Argument "--auto" -WorkingDirectory $PSScriptRoot

# Une seule instance a la fois (l'evenement peut arriver plusieurs fois pour une meme carte)
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2)

# S'execute dans votre session, pour que la fenetre de progression soit visible
$user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName $TaskName -Trigger $trigger -Action $action `
    -Settings $settings -Principal $principal `
    -Description "Trie automatiquement les photos quand une carte SD est connectée." -Force | Out-Null

Write-Host ""
Write-Host "Tâche '$TaskName' installée." -ForegroundColor Green
Write-Host "Programme : $Exe"
Write-Host "Branchez votre carte SD : le tri démarre tout seul après quelques secondes."
Write-Host "Si vous déplacez le dossier de Photo_Sorter.exe, relancez Installer.bat."
