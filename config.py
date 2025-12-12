"""
Конфигурация для Lighter Grid Bot

Все настройки загружаются из переменных окружения или имеют значения по умолчанию.
Для безопасности приватные ключи должны быть заданы через переменные окружения.
"""
import os
from typing import Optional
from dotenv import load_dotenv

# Загружаем переменные окружения из .env файла, если он существует
load_dotenv()


# ==================== Базовые настройки подключения ====================

# BASE_URL - URL API Lighter (testnet или mainnet)
# Примеры:
#   - Testnet: "https://testnet.zklighter.elliot.ai"
#   - Mainnet: "https://mainnet.zklighter.elliot.ai"
BASE_URL: str = os.getenv("LIGHTER_BASE_URL", "https://testnet.zklighter.elliot.ai")

# CHAIN_ID - Chain ID сети (304 для mainnet, 300 для testnet)
# Определяется автоматически из BASE_URL, но можно переопределить через env переменную
_chain_id_from_url = 304 if "mainnet" in BASE_URL else 300
CHAIN_ID: int = int(os.getenv("LIGHTER_CHAIN_ID", str(_chain_id_from_url)))

# ACCOUNT_INDEX - Индекс аккаунта в Lighter
# Можно найти через AccountApi.accounts_by_l1_address() или AccountApi.account()
ACCOUNT_INDEX: int = int(os.getenv("LIGHTER_ACCOUNT_INDEX", "0"))

# API_KEY_INDEX - Индекс API ключа (2-254, где 0 - desktop, 1 - mobile, 255 - все ключи)
API_KEY_INDEX: int = int(os.getenv("LIGHTER_API_KEY_INDEX", "2"))


# ==================== Приватные ключи ====================

# ETH_PRIVATE_KEY - Приватный ключ Ethereum аккаунта (64 символа hex без 0x)
# Используется для подписи транзакций на уровне L1 (создание/изменение API ключей)
# ОПЦИОНАЛЬНО: Не требуется для обычной торговли через API ключ
ETH_PRIVATE_KEY: Optional[str] = os.getenv("LIGHTER_ETH_PRIVATE_KEY")

# API_KEY_PRIVATE_KEY - Приватный ключ API ключа (80 символов hex без 0x)
# Используется для подписи транзакций через API ключ
# ОБЯЗАТЕЛЬНО: Должен быть задан через переменную окружения LIGHTER_API_KEY_PRIVATE_KEY
API_KEY_PRIVATE_KEY: Optional[str] = os.getenv("LIGHTER_API_KEY_PRIVATE_KEY")


# ==================== Настройки рынка ====================

# MARKET_INDEX - Индекс рынка для торговли (0 - BTC-USD perpetual, 2048 - ETH-USD spot)
MARKET_INDEX: int = int(os.getenv("LIGHTER_MARKET_INDEX", "0"))

# LEVERAGE - Размер плеча (например, 20 для 20x)
LEVERAGE: int = int(os.getenv("LIGHTER_LEVERAGE", "1"))

# MARGIN_MODE - Режим маржи ("cross" или "isolated")
# cross - кросс-маржа (общий баланс для всех позиций)
# isolated - изолированная маржа (отдельный баланс для каждой позиции)
MARGIN_MODE: str = os.getenv("LIGHTER_MARGIN_MODE", "cross").lower()


# ==================== Параметры сетки ====================

# GRID_RANGE_PCT - Общая ширина сетки от центра до края в процентах (priceRangePercent)
# Например, 2.0 означает сетку от -2% до +2% от mark price
# Рекомендуемый диапазон: 0.5-2% в зависимости от волатильности рынка
GRID_RANGE_PCT: float = float(os.getenv("LIGHTER_GRID_RANGE_PCT", "2.0"))

# GRID_ORDERS_PER_SIDE - Количество ордеров с каждой стороны от центра
# numBuyLevels - количество buy ордеров ниже центра
# numSellLevels - количество sell ордеров выше центра (может отличаться для longOnly стратегии)
GRID_NUM_BUY_LEVELS: int = int(os.getenv("LIGHTER_GRID_NUM_BUY_LEVELS", "5"))
GRID_NUM_SELL_LEVELS: int = int(os.getenv("LIGHTER_GRID_NUM_SELL_LEVELS", "5"))

# ORDER_SIZE_BTC - Размер каждого ордера в базовой валюте (BTC для BTC-USD)
# Автоматически конвертируется используя size_decimals из API
ORDER_SIZE_BTC: float = float(os.getenv("LIGHTER_ORDER_SIZE_BTC", "0.001"))

# STRATEGY_MODE - Режим стратегии
# "longOnly" - только лонги (sell ордера с reduce_only=True, не открывают шорты)
# "both" - лонги и шорты (sell ордера могут открывать шорт позиции)
STRATEGY_MODE: str = os.getenv("LIGHTER_STRATEGY_MODE", "longOnly").lower()


# ==================== Параметры поведения ====================

# INITIAL_ENTRY_ENABLED - Автоматически открывать начальную позицию при запуске бота
# Если True, бот откроет рыночный лонг ордер перед размещением сетки
INITIAL_ENTRY_ENABLED: bool = os.getenv("LIGHTER_INITIAL_ENTRY_ENABLED", "false").lower() == "true"

# INITIAL_ENTRY_SIZE - Размер начальной позиции в базовой валюте (BTC для BTC-USD)
# Это количество, которое будет куплено по рыночной цене при запуске бота
# Например, 0.002 BTC будет куплено по текущей рыночной цене
INITIAL_ENTRY_SIZE: float = float(os.getenv("LIGHTER_INITIAL_ENTRY_SIZE", "0.002"))

# MONITOR_INTERVAL - НЕ используется при WebSocket режиме (обновления приходят в реальном времени)
# Сохранен для обратной совместимости с REST polling режимом
MONITOR_INTERVAL: float = float(os.getenv("LIGHTER_MONITOR_INTERVAL", "5.0"))

# CANCEL_EXISTING_ORDERS_ON_START - Отменять ли существующие ордера при запуске
# true - отменить все существующие ордера и создать новую сетку (чистый старт)
# false - сохранить существующие ордера и восстановить состояние (продолжить работу)
CANCEL_EXISTING_ORDERS_ON_START: bool = os.getenv("LIGHTER_CANCEL_EXISTING_ON_START", "true").lower() == "true"


def validate_config():
    """Проверка корректности конфигурации"""
    if API_KEY_PRIVATE_KEY is None:
        raise ValueError("LIGHTER_API_KEY_PRIVATE_KEY не задан. Установите переменную окружения.")
    
    # Убираем пробелы и переносы строк перед проверкой
    api_key_clean = API_KEY_PRIVATE_KEY.strip()
    if len(api_key_clean) != 80:
        raise ValueError(f"API_KEY_PRIVATE_KEY должен быть 80 символов (hex без 0x), получено {len(api_key_clean)} символов")
    
    if API_KEY_INDEX < 2 or API_KEY_INDEX > 254:
        raise ValueError("API_KEY_INDEX должен быть в диапазоне 2-254")
    
    # Проверка ETH_PRIVATE_KEY только если он задан (Ethereum ключи обычно 64 символа)
    if ETH_PRIVATE_KEY is not None:
        eth_key_clean = ETH_PRIVATE_KEY.strip()
        if len(eth_key_clean) != 64:
            raise ValueError(f"ETH_PRIVATE_KEY должен быть 64 символа (hex без 0x), получено {len(eth_key_clean)} символов")
    
    if GRID_NUM_BUY_LEVELS < 1:
        raise ValueError("GRID_NUM_BUY_LEVELS должен быть не менее 1")
    
    if GRID_NUM_SELL_LEVELS < 1:
        raise ValueError("GRID_NUM_SELL_LEVELS должен быть не менее 1")
    
    if GRID_RANGE_PCT <= 0:
        raise ValueError("GRID_RANGE_PCT должен быть больше 0")
    
    if ORDER_SIZE_BTC <= 0:
        raise ValueError("ORDER_SIZE_BTC должен быть больше 0")
    
    if LEVERAGE < 1:
        raise ValueError("LEVERAGE должен быть не менее 1")
    
    if MARGIN_MODE not in ["cross", "isolated"]:
        raise ValueError("MARGIN_MODE должен быть 'cross' или 'isolated'")
    
    if STRATEGY_MODE not in ["longonly", "both"]:
        raise ValueError("STRATEGY_MODE должен быть 'longOnly' или 'both'")
    
    if INITIAL_ENTRY_ENABLED and INITIAL_ENTRY_SIZE <= 0:
        raise ValueError("INITIAL_ENTRY_SIZE должен быть больше 0 если INITIAL_ENTRY_ENABLED=true")

