#!/bin/bash
# Статус Lighter Grid Bot

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}=== Grid Bot Status ===${NC}"
echo ""

PID_FILE="$SCRIPT_DIR/bot.pid"

# Проверка процесса
BOT_RUNNING=false
BOT_PID=""

if [ -f "$PID_FILE" ]; then
    BOT_PID=$(cat "$PID_FILE")
    if ps -p $BOT_PID > /dev/null 2>&1; then
        BOT_RUNNING=true
    else
        rm -f "$PID_FILE"
    fi
fi

if [ "$BOT_RUNNING" = true ]; then
    UPTIME=$(ps -p $BOT_PID -o etime= 2>/dev/null | tr -d ' ')
    MEM=$(ps -p $BOT_PID -o rss= 2>/dev/null | tr -d ' ')
    MEM_MB=$((MEM / 1024))
    
    echo -e "${GREEN}✅ Бот РАБОТАЕТ${NC}"
    echo ""
    echo "   PID:     $BOT_PID"
    echo "   Uptime:  $UPTIME"
    echo "   Memory:  ${MEM_MB} MB"
else
    echo -e "${RED}❌ Бот НЕ запущен${NC}"
fi

# Проверка позиций
echo ""
echo -e "${BLUE}--- Позиции и ордера ---${NC}"
if [ -d "venv" ]; then
    source venv/bin/activate
    python scripts/check_positions.py 2>/dev/null
fi

# Последние логи
if [ -f "bot.log" ] && [ "$BOT_RUNNING" = true ]; then
    echo ""
    echo -e "${BLUE}--- Последние логи ---${NC}"
    tail -15 bot.log
fi

echo ""
echo "Команды:"
echo "  ./start.sh   - запустить"
echo "  ./stop.sh    - остановить"
echo "  ./restart.sh - перезапустить"
echo "  ./logs.sh    - логи в реальном времени"
