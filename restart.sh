#!/bin/bash
# Перезапуск Lighter Grid Bot (возобновление с текущей позицией)

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${YELLOW}🔄 Перезапуск Grid Bot${NC}"
echo ""

# Останавливаем процесс бота
PID_FILE="$SCRIPT_DIR/bot.pid"
if [ -f "$PID_FILE" ]; then
    BOT_PID=$(cat "$PID_FILE")
    if ps -p $BOT_PID > /dev/null 2>&1; then
        echo -e "${YELLOW}Останавливаю процесс (PID: $BOT_PID)...${NC}"
        kill -9 $BOT_PID 2>/dev/null
        sleep 1
        rm -f "$PID_FILE"
        echo -e "${GREEN}✅ Остановлен${NC}"
    else
        rm -f "$PID_FILE"
    fi
else
    PIDS=$(pgrep -f "python main.py" 2>/dev/null)
    if [ -n "$PIDS" ]; then
        kill -9 $PIDS 2>/dev/null
        echo -e "${GREEN}✅ Процессы остановлены${NC}"
    fi
fi

# НЕ отменяем ордера - просто перезапускаем
rm -rf __pycache__ lighter_bot/__pycache__ 2>/dev/null

echo ""
echo -e "${GREEN}🚀 Запускаю бота...${NC}"
source venv/bin/activate
nohup python main.py >> bot.log 2>&1 &
BOT_PID=$!
echo $BOT_PID > "$PID_FILE"

sleep 3

if ps -p $BOT_PID > /dev/null 2>&1; then
    echo -e "${GREEN}✅ Бот запущен! PID: $BOT_PID${NC}"
    echo ""
    echo -e "${YELLOW}Последние логи:${NC}"
    tail -25 bot.log
else
    echo -e "${RED}❌ Ошибка запуска!${NC}"
    tail -30 bot.log
    exit 1
fi
