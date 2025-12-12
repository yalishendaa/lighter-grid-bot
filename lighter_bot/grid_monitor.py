"""
Grid Monitor - мониторинг и управление grid-сеткой

Классическая логика grid-бота:
1. Сетка = фиксированные уровни с одинаковым шагом
2. BUY ордер исполнился → SELL на уровень ВЫШЕ (+1 шаг)
3. SELL ордер исполнился → BUY на уровень НИЖЕ (-1 шаг)

Это создаёт прибыль: купил дешево → продал дороже
"""
import asyncio
import logging
from dataclasses import dataclass
from typing import Dict, List, Optional

import lighter

import config
from .lighter_system import LighterSystem
from .trading_client import TradingClient

logger = logging.getLogger(__name__)


@dataclass
class GridLevel:
    """Один уровень сетки"""
    price: float                      # Цена уровня (фиксированная)
    order_id: Optional[int] = None    # ID текущего ордера (None = нет ордера)
    order_side: Optional[str] = None  # "buy" или "sell" или None
    size_btc: float = 0.0002          # Размер ордера


class GridMonitor:
    """
    Монитор grid-сетки
    
    Логика:
    - BUY filled на уровне N → создаём SELL на уровне N+1
    - SELL filled на уровне N → создаём BUY на уровне N-1
    """
    
    def __init__(
        self,
        lighter_system: LighterSystem,
        trading_client: TradingClient,
    ):
        self.lighter_system = lighter_system
        self.trading_client = trading_client
        self.ws_client = None
        
        # Список уровней сетки (отсортированный по цене)
        self.levels: List[GridLevel] = []
        
        # Шаг сетки (вычисляется автоматически)
        self.grid_step: float = 0.0
    
    def register_order(self, price: float, side: str, order_id: int, size_btc: float):
        """Регистрирует ордер на уровне сетки"""
        # Добавляем уровень
        level = GridLevel(
            price=price,
            order_id=order_id,
            order_side=side,
            size_btc=size_btc
        )
        self.levels.append(level)
        logger.info(f"📝 Registered {side.upper()} order {order_id} at ${price:.2f}")
    
    def _finalize_grid(self):
        """Финализирует сетку: сортирует и вычисляет шаг"""
        # Сортируем по цене
        self.levels.sort(key=lambda x: x.price)
        
        # Вычисляем шаг сетки (разница между соседними уровнями)
        if len(self.levels) >= 2:
            self.grid_step = self.levels[1].price - self.levels[0].price
        
        logger.info(f"📐 Grid step: ${self.grid_step:.2f}")
    
    def _find_level_by_order_id(self, order_id: int) -> tuple[Optional[GridLevel], int]:
        """Находит уровень по ID ордера, возвращает (level, index)"""
        for i, level in enumerate(self.levels):
            if level.order_id == order_id:
                return level, i
        return None, -1
    
    def _find_level_by_price(self, price: float) -> Optional[GridLevel]:
        """Находит уровень по цене (с погрешностью 0.1% от шага)"""
        tolerance = self.grid_step * 0.1 if self.grid_step > 0 else 1.0
        for level in self.levels:
            if abs(level.price - price) < tolerance:
                return level
        return None
    
    async def _on_order_filled(self, filled_level: GridLevel, level_index: int):
        """
        Обработка исполненного ордера
        
        BUY filled → SELL на цену + шаг
        SELL filled → BUY на цену - шаг
        """
        old_side = filled_level.order_side
        filled_price = filled_level.price
        
        # Определяем цену зеркального ордера
        if old_side == "buy":
            new_side = "sell"
            mirror_price = filled_price + self.grid_step
        else:
            new_side = "buy"
            mirror_price = filled_price - self.grid_step
        
        # Очищаем исполненный уровень
        filled_level.order_id = None
        filled_level.order_side = None
        
        logger.info(
            f"💰 {old_side.upper()} filled at ${filled_price:.2f} "
            f"→ placing {new_side.upper()} at ${mirror_price:.2f}"
        )
        
        # Ищем или создаём уровень для зеркального ордера
        target_level = self._find_level_by_price(mirror_price)
        
        if target_level is None:
            # Создаём новый уровень
            target_level = GridLevel(
                price=mirror_price,
                size_btc=filled_level.size_btc
            )
            self.levels.append(target_level)
            self.levels.sort(key=lambda x: x.price)
            logger.info(f"   Created new grid level at ${mirror_price:.2f}")
        
        # Проверяем, нет ли уже ордера на целевом уровне
        if target_level.order_id is not None:
            # Если на уровне ДРУГОЙ тип ордера - отменяем его
            if target_level.order_side != new_side:
                logger.info(
                    f"   Level ${target_level.price:.2f} has {target_level.order_side.upper()} "
                    f"order, cancelling to place {new_side.upper()}..."
                )
                try:
                    await self.trading_client.cancel_order(target_level.order_id)
                    logger.info(f"   ✅ Cancelled order {target_level.order_id}")
                    target_level.order_id = None
                    target_level.order_side = None
                    await asyncio.sleep(0.3)
                except Exception as e:
                    logger.error(f"   ❌ Failed to cancel: {e}")
                    return
            else:
                # Уже есть ордер нужного типа
                logger.info(
                    f"   Level ${target_level.price:.2f} already has "
                    f"{new_side.upper()} order {target_level.order_id}"
                )
                return
        
        # Небольшая задержка
        await asyncio.sleep(0.3)
        
        # Создаём ордер с retry логикой
        reduce_only = (new_side == "sell" and config.STRATEGY_MODE == "longonly")
        
        max_retries = 3
        for attempt in range(max_retries):
            result = await self.trading_client.place_limit_post_only(
                side=new_side,
                price=mirror_price,
                size_btc=target_level.size_btc,
                reduce_only=reduce_only
            )
            
            if result.success:
                target_level.order_id = result.order_id
                target_level.order_side = new_side
                logger.info(f"✅ {new_side.upper()} order {result.order_id} at ${mirror_price:.2f}")
                return
            
            # Обработка ошибок
            error_msg = str(result.error).lower()
            
            # Если ошибка маржи - не retry, просто логируем
            if "not enough margin" in error_msg or "margin" in error_msg:
                logger.warning(
                    f"⚠️  Not enough margin for {new_side} @ ${mirror_price:.2f}. "
                    f"Order will be created when margin becomes available."
                )
                return
            
            # Для других ошибок - retry
            if attempt < max_retries - 1:
                wait_time = (attempt + 1) * 0.5
                logger.warning(
                    f"⚠️  Failed to create {new_side} order (attempt {attempt + 1}/{max_retries}): {result.error}. "
                    f"Retrying in {wait_time}s..."
                )
                await asyncio.sleep(wait_time)
            else:
                logger.error(
                    f"❌ Failed to create {new_side} order after {max_retries} attempts: {result.error}"
                )
    
    def _on_account_update(self, account_id: int, account_data: dict):
        """Callback для WebSocket обновлений аккаунта"""
        trades = account_data.get('trades', {})
        if isinstance(trades, dict):
            for market_id, trades_list in trades.items():
                if isinstance(trades_list, list):
                    for trade in trades_list:
                        asyncio.create_task(self._process_trade(trade))
    
    async def _process_trade(self, trade: dict):
        """Обрабатывает trade event"""
        if not isinstance(trade, dict):
            return
        
        ask_order_id = trade.get('ask_client_id')  # Sell order
        bid_order_id = trade.get('bid_client_id')  # Buy order
        size = trade.get('size', '0')
        price = trade.get('price', 'N/A')
        
        logger.info(f"💰 Trade: ask={ask_order_id}, bid={bid_order_id}, size={size}, price={price}")
        
        # Проверяем, наш ли это ордер
        for order_id in [ask_order_id, bid_order_id]:
            if order_id:
                level, index = self._find_level_by_order_id(order_id)
                if level:
                    logger.info(f"   → Our {level.order_side.upper()} order at ${level.price:.2f}")
                    await self._on_order_filled(level, index)
                    break
    
    async def run(self):
        """Запуск WebSocket мониторинга с автоматическим переподключением"""
        # Финализируем сетку
        self._finalize_grid()
        
        logger.info("🚀 Starting Grid Monitor")
        logger.info(f"📊 Grid: {len(self.levels)} levels, step=${self.grid_step:.2f}")
        logger.info("=" * 50)
        
        for level in self.levels:
            side = level.order_side.upper() if level.order_side else "EMPTY"
            logger.info(f"   ${level.price:.2f}: {side} (id={level.order_id})")
        
        logger.info("=" * 50)
        logger.info("Logic: BUY filled → SELL above | SELL filled → BUY below")
        logger.info("=" * 50)
        
        # Цикл переподключения
        reconnect_delay = 5  # секунд
        max_reconnect_delay = 60
        
        while True:
            try:
                logger.info("🔌 Connecting to WebSocket...")
                self.ws_client = lighter.WsClient(
                    host=config.BASE_URL.replace("https://", ""),
                    order_book_ids=[],
                    account_ids=[config.ACCOUNT_INDEX],
                    on_account_update=self._on_account_update,
                )
                
                logger.info("✅ WebSocket connected, listening for trades...")
                await self.ws_client.run_async()
                
            except KeyboardInterrupt:
                logger.info("Grid monitor stopped by user")
                break
            except Exception as e:
                logger.error(f"❌ WebSocket error: {e}")
                logger.warning(f"⏳ Reconnecting in {reconnect_delay}s...")
                
                # Закрываем старое соединение если есть
                if self.ws_client:
                    try:
                        await self.ws_client.close()
                    except:
                        pass
                    self.ws_client = None
                
                # Ждём перед переподключением
                await asyncio.sleep(reconnect_delay)
                
                # Увеличиваем задержку (exponential backoff)
                reconnect_delay = min(reconnect_delay * 1.5, max_reconnect_delay)
