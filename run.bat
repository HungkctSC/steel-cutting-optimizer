@echo off
chcp 65001 > nul
title TỐI ƯU HÓA CẮT THÉP 1D - GOOGLE OR-TOOLS
cd /d "%~dp0"
if exist "SteelCuttingGUI.exe" (
    start "" "SteelCuttingGUI.exe"
) else if exist "SteelCuttingOptimizer.exe" (
    SteelCuttingOptimizer.exe
) else (
    python gui_app.py
)
