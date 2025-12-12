#!/bin/bash
# Запуск Lighter Grid Bot

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${GREEN}=== Lighter Grid Bot ===${NC}"
echo ""

# Проверка виртуального окружения
if [ ! -d "venv" ]; then
    echo -e "${RED}❌ venv не найден! Создайте: python3 -m venv venv${NC}"
    exit 1
fi

# Проверка .env
if [ ! -f ".env" ]; then
    echo -e "${RED}❌ .env не найден! Скопируйте: cp .env.example .env${NC}"
    exit 1
fi

# Проверка, не запущен ли уже бот
PID_FILE="$SCRIPT_DIR/bot.pid"
if [ -f "$PID_FILE" ]; then
    OLD_PID=$(cat "$PID_FILE")
    if ps -p "$OLD_PID" > /dev/null 2>&1; then
        echo -e "${YELLOW}⚠️  Бот уже запущен (PID: $OLD_PID)${NC}"
        echo "Используйте ./stop.sh для остановки или ./restart.sh для перезапуска"
        exit 1
    fi
    rm -f "$PID_FILE"
fi

# Очистка кэша Python
rm -rf __pycache__ lighter_bot/__pycache__ 2>/dev/null

# Активация venv и запуск
echo -e "${GREEN}🚀 Запускаю бота...${NC}"
source venv/bin/activate

# Запуск в фоне
nohup python main.py >> bot.log 2>&1 &
BOT_PID=$!
echo $BOT_PID > "$PID_FILE"

# Проверка запуска
sleep 3

if ps -p $BOT_PID > /dev/null 2>&1; then
    echo -e "${GREEN}✅ Бот запущен! PID: $BOT_PID${NC}"
    echo ""
    echo "Команды:"
    echo "  ./logs.sh    - логи в реальном времени"
    echo "  ./status.sh  - статус"
    echo "  ./stop.sh    - остановить"
    echo "  ./restart.sh - перезапустить"
    echo ""
    echo -e "${YELLOW}Последние логи:${NC}"
    tail -20 bot.log
else
    echo -e "${RED}❌ Не удалось запустить бота!${NC}"
    echo "Проверьте: tail -50 bot.log"
    rm -f "$PID_FILE"
    exit 1
fi
