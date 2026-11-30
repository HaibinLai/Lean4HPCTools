@echo off
rem Build one probe on a Windows GPU host against a static library build (MSVC + CUDA).
rem   build_probe.bat <name> [extra .lib]      probes\<name>.cpp -> bin\<name>.exe
rem Configure with environment variables (no paths are hard-coded):
rem   VCVARS   path of vcvars64.bat          CUDA_ROOT  CUDA toolkit (include\, lib\x64\)
rem   LIB_INC  include flags for the library  LIB_LIBS   the library's .lib files and its BLAS
if "%VCVARS%"=="" ( echo UNAVAILABLE set VCVARS & exit /b 3 )
call "%VCVARS%" >nul
if not exist bin mkdir bin
cl /nologo /std:c++17 /O2 /EHsc /MD /openmp /I"%CUDA_ROOT%\include" %LIB_INC% probes\%1.cpp /Fobin\%1.obj /Febin\%1.exe ^
   /link /LIBPATH:"%CUDA_ROOT%\lib\x64" %LIB_LIBS% %2 cudart.lib cublas.lib
echo PROBE_BUILD_EXIT %ERRORLEVEL%
