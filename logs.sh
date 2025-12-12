#!/bin/bash
# Просмотр логов Lighter Grid Bot в реальном времени

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# Цвета для вывода
BLUE='\033[0;34m'
NC='\033[0m'

if [ ! -f "bot.log" ]; then
    echo "Лог файл не найден: bot.log"
    exit 1
fi

echo -e "${BLUE}=== Lighter Grid Bot Logs ===${NC}"
echo "Нажмите Ctrl+C для выхода"
echo ""

tail -f bot.log

