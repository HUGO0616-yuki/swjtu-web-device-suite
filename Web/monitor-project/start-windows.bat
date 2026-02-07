@echo off
echo Starting Monitor Project...

docker-compose up -d --build

timeout /t 30 /nobreak >nul

echo Monitor Project Started!
echo Frontend: http://localhost:5173
echo Backend: http://localhost:8002/docs
pause
