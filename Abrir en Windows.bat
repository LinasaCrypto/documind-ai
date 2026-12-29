@echo off
setlocal
cd /d "%~dp0"
if not exist iniciar.py (
  echo Primero extrae el ZIP: clic derecho, "Extraer todo". Luego abre este archivo desde la carpeta extraida.
  goto :fin
)
call :buscar
if defined PY goto :abrir

echo Este proyecto necesita Python y no lo encontre en este equipo.
where winget >nul 2>nul
if errorlevel 1 goto :manual
choice /c SN /m "Lo instalo ahora desde el catalogo de Microsoft (winget)"
if errorlevel 2 goto :manual
winget install --exact --id Python.Python.3.13 --scope user
call :buscar
if defined PY goto :abrir

:manual
echo Instala Python desde la pagina que se va a abrir y vuelve a abrir este archivo.
start "" https://www.python.org/downloads/windows/
goto :fin

:abrir
%PY% iniciar.py
goto :fin

:buscar
rem Prueba cada opcion: el "python" que trae Windows es solo un acceso a la tienda.
set "PY="
call :probar py -3
call :probar python
for /d %%D in ("%LocalAppData%\Programs\Python\Python3*") do call :probar "%%~D\python.exe"
exit /b 0

:probar
if defined PY exit /b 0
%* -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul
if not errorlevel 1 set PY=%*
exit /b 0

:fin
echo.
pause
