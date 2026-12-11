@echo off
rem Lance PovIcon : exe a la racine (paquet release) ou build local.
if exist "%~dp0pov-icon.exe" (
    start "" "%~dp0pov-icon.exe"
) else (
    start "" "%~dp0ico-tool-rs\target\release\pov-icon.exe"
)
