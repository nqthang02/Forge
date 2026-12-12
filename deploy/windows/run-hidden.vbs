' Run auto-update.ps1 without a console window (called by Task Scheduler every few minutes).
Set fso = CreateObject("Scripting.FileSystemObject")
here = fso.GetParentFolderName(WScript.ScriptFullName)
cmd = "powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File """ & here & "\auto-update.ps1"""
CreateObject("WScript.Shell").Run cmd, 0, True
