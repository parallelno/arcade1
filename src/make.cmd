@echo off
setlocal
for /d %%i in ("%~dp0..\..\tools\host\llvm-mingw-*") do set "MAKEBIN=%%~fi\busybox\bin"
"%MAKEBIN%\make.exe" %*
