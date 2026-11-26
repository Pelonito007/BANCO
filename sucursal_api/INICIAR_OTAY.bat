@echo off
setlocal
cd /d "%~dp0"
echo === Banco Municipal de Tijuana - API Otay ===
if not exist .env (
  echo Falta sucursal_api\.env. Configura el archivo .env incluido.
  exit /b 1
)
if not exist .venv (py -m venv .venv)
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt
if "%SUCURSAL_API_PORT%"=="" set "SUCURSAL_API_PORT=5101"
if "%BMT_OTAY_LISTEN%"=="" set "BMT_OTAY_LISTEN=127.0.0.1:%SUCURSAL_API_PORT%"
echo API Otay escuchando en %BMT_OTAY_LISTEN%
echo Para Tailscale usa: set BMT_OTAY_LISTEN=100.X.X.X:5101
waitress-serve --listen=%BMT_OTAY_LISTEN% server:app
endlocal
