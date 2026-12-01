@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo.
  echo  No se encontro Python en el PATH.
  echo  Puedes abrir index.html directamente con doble clic,
  echo  o instalar Python desde https://www.python.org/downloads/
  echo.
  pause
  exit /b 1
)

echo.
echo  Iniciando Digiverso Showcase...
echo  Se abrira http://localhost:4173 en tu navegador.
echo.

python server.py --port 4173 --open

if errorlevel 1 pause
endlocal
