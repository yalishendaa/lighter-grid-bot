#!/bin/bash
# Полная остановка Lighter Grid Bot (отменяет ордера)

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

PID_FILE="$SCRIPT_DIR/bot.pid"

echo -e "${RED}=== Остановка Grid Bot ===${NC}"
echo ""

# Останавливаем процесс
if [ -f "$PID_FILE" ]; then
    BOT_PID=$(cat "$PID_FILE")
    if ps -p $BOT_PID > /dev/null 2>&1; then
        echo -e "${YELLOW}🛑 Останавливаю процесс (PID: $BOT_PID)...${NC}"
        kill -9 $BOT_PID 2>/dev/null
        sleep 1
        rm -f "$PID_FILE"
        echo -e "${GREEN}✅ Процесс остановлен${NC}"
    else
        rm -f "$PID_FILE"
    fi
else
    PIDS=$(pgrep -f "python main.py" 2>/dev/null)
    if [ -n "$PIDS" ]; then
        kill -9 $PIDS 2>/dev/null
        echo -e "${GREEN}✅ Процессы остановлены${NC}"
    else
        echo -e "${YELLOW}Бот не запущен${NC}"
    fi
fi

# Отменяем все ордера
if [ -d "venv" ]; then
    echo ""
    echo -e "${YELLOW}Отменяю все ордера...${NC}"
    source venv/bin/activate
    python scripts/cancel_all_orders.py 2>/dev/null
    echo -e "${GREEN}✅ Ордера отменены${NC}"
fi

echo ""
echo -e "${GREEN}✅ Бот остановлен, ордера отменены${NC}"
echo ""
echo -e "${YELLOW}⚠️  Позиция НЕ закрыта (закройте вручную если нужно)${NC}"
echo "   python scripts/close_position.py"
