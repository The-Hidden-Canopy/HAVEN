Option Explicit

' The package's first-run affordance. Haven.exe is a self-contained launcher;
' this script exists for users who prefer a double-clickable script and keeps
' even the launcher's error path out of a console window.
Dim shell, fileSystem, root, launcher
Set shell = CreateObject("WScript.Shell")
Set fileSystem = CreateObject("Scripting.FileSystemObject")
root = fileSystem.GetParentFolderName(WScript.ScriptFullName)
launcher = fileSystem.BuildPath(root, "Haven.exe")
shell.CurrentDirectory = root
shell.Run """" & launcher & """", 0, False
