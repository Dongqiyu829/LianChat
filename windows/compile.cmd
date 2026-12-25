@echo off
setlocal
call "%~1" >nul
if errorlevel 1 exit /b 1
rc /nologo /c65001 assets.rc
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /utf-8 /MT /O1 /GL /Gy /Gw /GS /guard:cf /sdl /W4 /DUNICODE /D_UNICODE /I. /Ibuild\native\include /EHsc ..\main.cpp assets.res build\native\x64\WebView2LoaderStatic.lib cabinet.lib user32.lib shell32.lib shlwapi.lib ole32.lib oleaut32.lib advapi32.lib version.lib /link /LTCG /OPT:REF /OPT:ICF /INCREMENTAL:NO /SUBSYSTEM:WINDOWS /DYNAMICBASE /HIGHENTROPYVA /NXCOMPAT /guard:cf /CETCOMPAT /MANIFEST:NO /Brepro /OUT:client.exe
if errorlevel 1 exit /b 1
dumpbin /nologo /dependents client.exe
endlocal
