start "Hakeem server" cmd /k python main.py
cd client
if not exist node_modules call npm install
call npm run desktop
