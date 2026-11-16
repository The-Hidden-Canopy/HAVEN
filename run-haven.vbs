Option Explicit

' Double-clickable, silent companion for the repository launcher. The normal
' native path already uses pythonw/pyw; this wrapper also hides the short-lived
' batch host so a new user never has to keep a terminal window open.
Dim shell, fileSystem, root, launcher
Set shell = CreateObject("WScript.Shell")
Set fileSystem = CreateObject("Scripting.FileSystemObject")
root = fileSystem.GetParentFolderName(WScript.ScriptFullName)
launcher = fileSystem.BuildPath(root, "run-haven.bat")
shell.CurrentDirectory = root
shell.Run """" & launcher & """", 0, False
