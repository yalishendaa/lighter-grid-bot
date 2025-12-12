#!/usr/bin/env python3
"""
Точка входа для Lighter Grid Bot
"""
import asyncio
import logging
import sys

import config
from lighter_bot.lighter_system import LighterSystem
from lighter_bot.trading_client import TradingClient
from lighter_bot.grid import GridBuilder
from lighter_bot.grid_monitor import GridMonitor

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)


async def main():
    """Основная функция запуска бота"""
    logger.info("lighter grid bot started")
    
    # Валидация конфигурации
    try:
        config.validate_config()
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        return
    
    # Инициализация системы Lighter
    lighter_system = LighterSystem()
    
    try:
        # Проверка подключения и получение данных аккаунта
        if not await lighter_system.check_health():
            logger.error("Failed to connect to Lighter")
            return
        
        # Получение mark price
        mark_price = await lighter_system.get_mark_price()
        if mark_price is None:
            logger.error("Failed to get mark price")
            return
        
        logger.info(f"BTC-USD Mark Price: ${mark_price:.2f}")
        
        # Установка плеча и режима маржи
        margin_mode = lighter_system.signer_client.CROSS_MARGIN_MODE if config.MARGIN_MODE == "cross" else lighter_system.signer_client.ISOLATED_MARGIN_MODE
        logger.info(f"Setting leverage: {config.LEVERAGE}x, margin_mode: {config.MARGIN_MODE}")
        tx, tx_hash, err = await lighter_system.signer_client.update_leverage(
            market_index=config.MARKET_INDEX,
            margin_mode=margin_mode,
            leverage=config.LEVERAGE
        )
        if err is not None:
            logger.error(f"Failed to set leverage: {err}")
            return
        logger.info(f"Leverage set successfully: tx_hash={tx_hash}")
        
        # Создание TradingClient
        trading_client = TradingClient(lighter_system)
        
        # Проверка существующих ордеров для восстановления состояния
        # Примечание: Для работы восстановления может потребоваться авторизация
        existing_orders = None
        
        # Всегда отменяем существующие ордера перед запуском (для безопасности)
        if config.CANCEL_EXISTING_ORDERS_ON_START:
            logger.info("Cancelling all existing orders before startup...")
            try:
                cancel_result = await trading_client.cancel_all()
                if cancel_result.success:
                    logger.info("✅ All existing orders cancelled")
                else:
                    logger.warning(f"Cancel all failed: {cancel_result.error}")
            except Exception as e:
                logger.warning(f"Could not cancel orders: {e}")
        else:
            logger.info("💾 CANCEL_EXISTING_ON_START=false: trying to restore state...")
            try:
                # Пытаемся получить активные ордера (может потребовать auth)
                existing_orders = await lighter_system.order_api.account_active_orders(
                    account_index=config.ACCOUNT_INDEX,
                    market_id=config.MARKET_INDEX
                )
                
                if existing_orders and hasattr(existing_orders, 'orders') and len(existing_orders.orders) > 0:
                    logger.info(f"Found {len(existing_orders.orders)} active orders - will attempt to restore")
                else:
                    logger.info("No active orders found to restore")
                    existing_orders = None
            except Exception as e:
                logger.warning(f"Could not retrieve existing orders (this is OK): {e}")
                logger.info("Starting with clean state...")
                existing_orders = None
        
        # Открытие начальной позиции (если включено)
        entry_price = None  # Фактическая цена входа
        
        if config.INITIAL_ENTRY_ENABLED:
            logger.info(
                f"Opening initial long position: {config.INITIAL_ENTRY_SIZE} BTC "
                f"at market price ~${mark_price:.2f}"
            )
            entry_result = await trading_client.place_market_order(
                side="buy",
                size_btc=config.INITIAL_ENTRY_SIZE
            )
            
            if entry_result.success:
                entry_cost = config.INITIAL_ENTRY_SIZE * mark_price
                logger.info(
                    f"✅ Initial market order placed: "
                    f"{config.INITIAL_ENTRY_SIZE} BTC (~${entry_cost:.2f}), "
                    f"order_id: {entry_result.order_id}"
                )
                
                # ⏳ ОЖИДАЕМ ИСПОЛНЕНИЯ МАРКЕТ ОРДЕРА
                logger.info("⏳ Waiting for market order to fill...")
                await asyncio.sleep(3)  # Даем время на исполнение
                
                # Получаем фактическую цену входа из позиции
                try:
                    account_response = await lighter_system.account_api.account(
                        by="index",
                        value=str(config.ACCOUNT_INDEX)
                    )
                    
                    if account_response.accounts and account_response.accounts[0].positions:
                        for position in account_response.accounts[0].positions:
                            if position.market_id == config.MARKET_INDEX:
                                # Атрибут называется avg_entry_price (не average_entry_price)
                                entry_price = float(position.avg_entry_price)
                                position_size = float(position.position)  # Размер позиции в атрибуте position
                                logger.info(
                                    f"✅ Position filled at entry price: ${entry_price:.2f}, "
                                    f"size: {position_size} BTC"
                                )
                                break
                except Exception as e:
                    logger.warning(f"Could not get actual entry price: {e}, using mark price")
                
                if entry_price is None or entry_price <= 0:
                    entry_price = mark_price
                    logger.warning(f"Using mark price ${mark_price:.2f} as entry price")
            else:
                logger.error(f"Failed to open initial position: {entry_result.error}")
                logger.warning("Continuing with grid placement anyway...")
        
        # Создаем GridMonitor для отслеживания ордеров
        grid_monitor = GridMonitor(lighter_system, trading_client)
        
        # Построение грид-сетки
        grid_center_price = entry_price if (entry_price is not None and entry_price > 0) else mark_price
        
        logger.info(f"📊 Building grid from center price: ${grid_center_price:.2f}")
        if entry_price is not None:
            logger.info(f"   (Using actual entry price from filled position)")
        else:
            logger.info(f"   (Using mark price, no position opened)")
        
        grid_levels = GridBuilder.build_grid(grid_center_price)
        logger.info(f"Grid built: {len(grid_levels)} levels")
        
        # Сортируем уровни по расстоянию от центра (от ближних к дальним)
        def distance_from_center(level):
            return abs(level.price - grid_center_price)
        
        grid_levels_sorted = sorted(grid_levels, key=distance_from_center)
        
        # Размещение ордеров сетки ОТ ЦЕНТРА К КРАЯМ
        logger.info("Placing grid orders from center to edges...")
        
        success_count = 0
        error_count = 0
        margin_errors = 0
        
        for level in grid_levels_sorted:
            # Sell ордера делаем reduce-only для longOnly стратегии
            reduce_only = (level.side == "sell" and config.STRATEGY_MODE == "longonly")
            
            result = await trading_client.place_limit_post_only(
                side=level.side,
                price=level.price,
                size_btc=level.size_btc,
                reduce_only=reduce_only
            )
            
            if result.success:
                success_count += 1
                logger.info(
                    f"✅ Order placed: {level.side.upper()} @ ${level.price:.2f} "
                    f"(size: {level.size_btc} BTC, order_id: {result.order_id})"
                )
                
                # Регистрируем ордер в мониторе
                grid_monitor.register_order(
                    price=level.price,
                    side=level.side,
                    order_id=result.order_id,
                    size_btc=level.size_btc
                )
            else:
                error_count += 1
                error_msg = str(result.error).lower()
                
                # Проверяем ошибку маржи
                if "not enough margin" in error_msg or "margin" in error_msg:
                    margin_errors += 1
                    logger.warning(
                        f"⚠️  Not enough margin for {level.side} @ ${level.price:.2f} "
                        f"(distance: ${abs(level.price - grid_center_price):.2f} from center) - SKIPPING"
                    )
                    # Если маржи не хватило - пропускаем дальние уровни
                    if margin_errors >= 2:
                        logger.warning(
                            f"⚠️  Multiple margin errors ({margin_errors}). "
                            f"Stopping placement of distant levels to preserve margin."
                        )
                        break
                else:
                    logger.error(
                        f"❌ Failed to place {level.side} @ ${level.price:.2f}: {result.error}"
                    )
            
            # Небольшая задержка между ордерами
            await asyncio.sleep(0.1)
        
        logger.info(
            f"Grid orders placement completed: {success_count} successful, {error_count} failed"
        )
        if margin_errors > 0:
            logger.warning(
                f"⚠️  {margin_errors} levels skipped due to insufficient margin"
            )
        
        # Запуск цикла мониторинга
        if success_count > 0:
            logger.info("=" * 50)
            logger.info("🚀 Grid Bot is running!")
            logger.info("=" * 50)
            logger.info("Logic:")
            logger.info("  • BUY filled → place SELL at same level")
            logger.info("  • SELL filled → place BUY at same level")
            logger.info("Press Ctrl+C to stop.")
            logger.info("=" * 50)
            
            await grid_monitor.run()
        else:
            logger.error("No orders placed successfully, exiting")
            
    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
    finally:
        # Закрытие соединений
        await lighter_system.close()


if __name__ == "__main__":
    asyncio.run(main())

