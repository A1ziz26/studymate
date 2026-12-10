@echo off
title Studymate Startup

echo ==================================
echo       STARTING STUDYMATE
echo ==================================

:: 1. Create Python venv if missing
if not exist "Backend\venv\Scripts\activate.bat" (
    echo Creating Python 3.12 virtual environment...
    cd /d Backend
    py -3.12 -m venv venv
    cd ..
)

:: 2. Start Python Backend
echo Starting Python Backend...
start "Studymate Backend" cmd /k "cd /d Backend && venv\Scripts\activate && uvicorn app.main:app"

:: 3. Start React Frontend
echo Starting React Frontend...
start "Studymate Frontend" cmd /k "cd /d frontend\studymate && npm run dev -- --port 3000"

:: 4. Start Cloudflare Quick Tunnel
echo Starting Cloudflare Tunnel...

powershell -NoProfile -Command ^
  "$p = Start-Process cloudflared -ArgumentList 'tunnel --url http://localhost:3000' -PassThru -RedirectStandardOutput tunnel.log -RedirectStandardError tunnel-error.log; " ^
  "Write-Host 'Waiting for Cloudflare URL...'; " ^
  "$url = $null; " ^
  "for ($i=0; $i -lt 30 -and !$url; $i++) { " ^
  "Start-Sleep -Seconds 1; " ^
  "$content = (Get-Content tunnel.log,tunnel-error.log -Raw -ErrorAction SilentlyContinue); " ^
  "if ($content -match 'https://[a-zA-Z0-9-]+\.trycloudflare\.com') { $url = $matches[0] } " ^
  "}; " ^
  "if ($url) { Write-Host ''; Write-Host 'YOUR CLOUDFLARE URL:' -ForegroundColor Green; Write-Host $url -ForegroundColor Cyan; Set-Clipboard $url } " ^
  "else { Write-Host 'Could not capture URL. Check tunnel-error.log' -ForegroundColor Red }"

echo.
echo ==================================
echo       STUDYMATE STARTED
echo ==================================

pause
