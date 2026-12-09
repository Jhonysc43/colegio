' ============================================================
'  Receita Colegio Notarial do Brasil - abre o sistema sem janela preta.
'  Fica na raiz da pasta do sistema (ex.: Z:\ReceitaCNB). O atalho da Area de Trabalho aponta para ele.
' ============================================================
Option Explicit
Dim sh, fso, raiz, pasta, py, logArq, marca, url, q, iniciandoAgora, i, arqMarca

Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
raiz = fso.GetParentFolderName(WScript.ScriptFullName)
pasta = sh.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\ReceitaCNB"
py = pasta & "\venv\Scripts\python.exe"
logArq = pasta & "\ultima_execucao.log"
marca = pasta & "\iniciando.txt"
url = "http://localhost:8501"
q = Chr(34)

Function SistemaNoAr()
    Dim http
    SistemaNoAr = False
    On Error Resume Next
    Set http = CreateObject("MSXML2.ServerXMLHTTP.6.0")
    http.setTimeouts 1000, 1000, 1000, 2000
    http.open "GET", url & "/_stcore/health", False
    http.send
    If Err.Number = 0 Then
        If http.status = 200 Then SistemaNoAr = True
    End If
    Err.Clear
    On Error GoTo 0
End Function

' 1. Computador preparado?
If Not fso.FileExists(py) Then
    MsgBox "Este computador ainda não foi preparado para o sistema." & vbCrLf & vbCrLf & _
           "Execute uma vez o arquivo " & q & "Instalar neste computador.bat" & q & ", na pasta:" & vbCrLf & raiz, _
           vbExclamation, "Receita CNB"
    WScript.Quit 1
End If

' 2. Já está aberto neste computador? Só abre o navegador.
If SistemaNoAr() Then
    sh.Run url
    WScript.Quit 0
End If

' 3. Outro clique já está abrindo o sistema (há menos de 2 minutos)? Só espera.
iniciandoAgora = False
If fso.FileExists(marca) Then
    If DateDiff("s", fso.GetFile(marca).DateLastModified, Now) < 120 Then iniciandoAgora = True
End If

If Not iniciandoAgora Then
    Set arqMarca = fso.CreateTextFile(marca, True)
    arqMarca.Close
    ' Executa o .bat escondido (0 = sem janela), guardando as mensagens no registro
    sh.Run "cmd /c " & q & q & raiz & "\Abrir Receita CNB.bat" & q & " > " & q & logArq & q & " 2>&1" & q, 0, False
End If

sh.Popup "Abrindo o sistema... aguarde alguns segundos.", 3, "Receita CNB", vbInformation

' 4. Espera o sistema responder (até 90 s). Na primeira abertura, o próprio sistema abre o navegador.
For i = 1 To 90
    If SistemaNoAr() Then
        If fso.FileExists(marca) Then fso.DeleteFile marca
        If iniciandoAgora Then sh.Run url
        WScript.Quit 0
    End If
    WScript.Sleep 1000
Next

If fso.FileExists(marca) Then fso.DeleteFile marca
MsgBox "Não foi possível abrir o sistema." & vbCrLf & vbCrLf & _
       "Tire um print desta mensagem e envie, junto com o arquivo:" & vbCrLf & logArq, _
       vbCritical, "Receita CNB"
WScript.Quit 1
