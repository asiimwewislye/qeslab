#!/bin/bash
export WINEPREFIX=/root/.wine
export DISPLAY=:1
Xvfb :1 -screen 0 1024x768x16 &
sleep 5
wine /root/.wine/drive_c/Program\ Files/MetaTrader\ 5/terminal64.exe /portable
