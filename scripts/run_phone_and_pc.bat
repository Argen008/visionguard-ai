@echo off
REM VisionGuard AI — start Backend + dashboard for this PC and phones on the same Wi-Fi.
REM Double-click this file. It binds 0.0.0.0 and prints the LAN URL.

cd /d "%~dp0"
call "%~dp0run_local.bat" Lan
