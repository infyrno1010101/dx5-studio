Unicode true
RequestExecutionLevel user
!include "MUI2.nsh"
!include "x64.nsh"
Name "DX5 Studio ${VERSION}"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\DX5 Studio"
SetCompressor /SOLID lzma
SetCompressorDictSize 8
!define MUI_ICON "${ICON}"
!define MUI_UNICON "${ICON}"
!define MUI_WELCOMEPAGE_TEXT "Install DX5 Studio for this user. Python, Qt, USB HID support and the EQ tools are included.$\r$\n$\r$\nClose DX5 Studio before continuing. Your personal library is stored separately."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\app\DX5 Studio.exe"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\DX5Studio"
Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_OK "DX5 Studio requires 64-bit Windows."
    Abort
  ${EndIf}
FunctionEnd
Section
  SetOutPath "$INSTDIR\app"
  File /r "${PAYLOAD}/*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\DX5 Studio.lnk" "$INSTDIR\app\DX5 Studio.exe"
  CreateShortcut "$DESKTOP\DX5 Studio.lnk" "$INSTDIR\app\DX5 Studio.exe"
  WriteRegStr HKCU "${KEY}" "DisplayName" "DX5 Studio"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\app\DX5 Studio.exe"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${KEY}" "NoRepair" 1
SectionEnd
Section "Uninstall"
  Delete "$SMPROGRAMS\DX5 Studio.lnk"
  Delete "$DESKTOP\DX5 Studio.lnk"
  DeleteRegKey HKCU "${KEY}"
  !include "${FILELIST}"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
