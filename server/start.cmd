@echo off
rem Starts the server and opens the page. Close this window to stop it.
title Chimera
cd /d "%~dp0"
python serve.py --open
