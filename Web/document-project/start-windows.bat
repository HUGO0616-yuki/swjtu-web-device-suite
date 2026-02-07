@echo off
echo Starting Document Project...

docker-compose up -d --build

timeout /t 30 /nobreak >nul

echo Document Project Started!
echo Frontend: http://localhost:3002
echo Backend: http://localhost:8003/docs
pause
