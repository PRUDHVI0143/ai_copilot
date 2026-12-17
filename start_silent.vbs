Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
WshShell.CurrentDirectory = scriptDir

py313 = WshShell.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\Microsoft\WindowsApps\pythonw3.13.exe"
If fso.FileExists(py313) Then
    pythonExe = """" & py313 & """"
Else
    pythonExe = "pythonw.exe"
End If

WshShell.Run pythonExe & " """ & scriptDir & "\app.py""", 1, False
