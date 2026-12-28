# Nimmt die Aufgabe und die Dateien beim Deinstallieren wieder weg (Administrator).
Unregister-ScheduledTask -TaskName 'AnschlussReset' -TaskPath '\SimpleVNA\' -Confirm:$false -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force (Join-Path $env:ProgramData 'SimpleVNA') -ErrorAction SilentlyContinue
