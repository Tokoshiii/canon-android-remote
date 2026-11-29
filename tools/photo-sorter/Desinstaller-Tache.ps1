# Supprime la tache planifiee "Photo Sorter - carte SD".
$TaskName = "Photo Sorter - carte SD"
if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host "Tâche '$TaskName' supprimée." -ForegroundColor Green
} else {
    Write-Host "La tâche '$TaskName' n'est pas installée."
}
