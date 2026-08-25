; NSIS 安装脚本 - 小说阅读器
; 使用方法：makensis installer.nsi

!define APPNAME "小说阅读器"
!define VERSION "1.1.0"
!define EXENAME "NovelReader.exe"
!define ORG "NovelReader"

Name "${APPNAME}"
OutFile "..\dist\${APPNAME}-${VERSION}-Setup.msi"
InstallDir "$PROGRAMFILES\${ORG}\${APPNAME}"
RequestExecutionLevel admin

Section "主程序" SecMain
  SetOutPath "$INSTDIR"
  File "..\dist\${EXENAME}"
  File "..\config.ini"
  SetOutPath "$INSTDIR\data"
  File "..\data\dict_s2t.json"

  CreateDirectory "$SMPROGRAMS\${APPNAME}"
  CreateShortCut "$SMPROGRAMS\${APPNAME}\${APPNAME}.lnk" "$INSTDIR\${EXENAME}"
  CreateShortCut "$DESKTOP\${APPNAME}.lnk" "$INSTDIR\${EXENAME}"

  WriteUninstaller "$INSTDIR\uninstall.exe"
SectionEnd

Section "卸载"
  Delete "$INSTDIR\${EXENAME}"
  Delete "$INSTDIR\config.ini"
  Delete "$INSTDIR\uninstall.exe"
  RMDir /r "$INSTDIR\data"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\${APPNAME}\${APPNAME}.lnk"
  RMDir "$SMPROGRAMS\${APPNAME}"
  Delete "$DESKTOP\${APPNAME}.lnk"
SectionEnd
