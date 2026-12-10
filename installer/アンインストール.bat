@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo War in the North 日本語修正補完パッチを外し、元のテキストに戻します。
echo ゲームを終了してから続けてください。
echo.
pause
"%~dp0WitNJPFix.exe" uninstall %1
echo.
pause
