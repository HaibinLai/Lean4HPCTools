@echo off
rem Run the portable ESBMC Windows build on one harness and property.
rem   run_esbmc.bat <harness-without-extension> <PROP> <unwind> "<-D defines and ESBMC options>" <tag>
rem ESBMC_EXE defaults to release\bin\esbmc.exe next to this script's working directory.  The defines are passed in ONE
rem quoted argument because cmd splits "-DN=3" at the '='.  Output: verdict lines; full log out_<tag>.txt.
rem Notes for the Windows build (8.8): only z3 is built in (no --boolector), --timeout is not implemented, its <cmath>
rem model fails to parse (test NaN with x != x instead), and single-letter macros (-DN, -DR, -DC) clash with its STL
rem headers.  Killing esbmc.exe does not stop a calling .bat loop; stop the cmd that runs the loop as well.
setlocal
if "%ESBMC_EXE%"=="" set ESBMC_EXE=release\bin\esbmc.exe
set T0=%TIME%
"%ESBMC_EXE%" %1.cpp -DPROP=%2 %~4 --unwind %3 > out_%5.txt 2>&1
if not exist %1.cpp "%ESBMC_EXE%" %1.c -DPROP=%2 %~4 --unwind %3 > out_%5.txt 2>&1
echo == %5: %1 PROP=%2 %~4 unwind=%3 start=%T0% end=%TIME%
findstr /c:"VERIFICATION" /c:"properties failed" /c:"ERROR" out_%5.txt
endlocal
