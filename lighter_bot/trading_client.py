"""
Тонкая обёртка над SDK для работы с ордерами
"""
import logging
import time
from typing import Literal, Optional, Tuple
from dataclasses import dataclass

import config
from lighter_bot.lighter_system import LighterSystem


logger = logging.getLogger(__name__)


@dataclass
class OrderResult:
    """Результат размещения ордера"""
    success: bool
    order_id: Optional[int] = None  # client_order_index
    tx_hash: Optional[str] = None
    error: Optional[str] = None


class TradingClient:
    """Тонкая обёртка над SDK для работы с ордерами"""
    
    def __init__(self, lighter_system: LighterSystem):
        """
        Инициализация TradingClient
        
        Args:
            lighter_system: Экземпляр LighterSystem
        """
        self.lighter_system = lighter_system
        self.signer_client = lighter_system.signer_client
        self.market_index = config.MARKET_INDEX
        
        # Счётчик для генерации уникальных client_order_index
        self._order_counter = int(time.time() * 1000) % (2**31)
        
        # Кэш для size_decimals и price_decimals (будут загружены при первом использовании)
        self._size_decimals: Optional[int] = None
        self._price_decimals: Optional[int] = None
    
    def _get_next_order_index(self) -> int:
        """Генерирует следующий уникальный client_order_index"""
        self._order_counter += 1
        return self._order_counter
    
    async def _get_market_decimals(self) -> Tuple[int, int]:
        """Получает size_decimals и price_decimals из order book details"""
        if self._size_decimals is None or self._price_decimals is None:
            try:
                order_book_details = await self.lighter_system.order_api.order_book_details(
                    market_id=self.market_index
                )
                # Ищем наш рынок
                for perp_detail in order_book_details.order_book_details:
                    if perp_detail.market_id == self.market_index:
                        self._size_decimals = perp_detail.size_decimals
                        self._price_decimals = perp_detail.price_decimals
                        logger.info(
                            f"Market {self.market_index} size_decimals: {self._size_decimals}, "
                            f"price_decimals: {self._price_decimals}"
                        )
                        break
                
                if self._size_decimals is None:
                    # Значение по умолчанию
                    self._size_decimals = 4
                    logger.warning(f"size_decimals not found, using default: {self._size_decimals}")
                if self._price_decimals is None:
                    # Значение по умолчанию
                    self._price_decimals = 2
                    logger.warning(f"price_decimals not found, using default: {self._price_decimals}")
            except Exception as e:
                logger.error(f"Failed to get market decimals: {e}, using defaults")
                if self._size_decimals is None:
                    self._size_decimals = 4
                if self._price_decimals is None:
                    self._price_decimals = 2
        
        return self._size_decimals, self._price_decimals
    
    def _btc_to_base_amount(self, btc: float, size_decimals: int) -> int:
        """
        Конвертирует размер в базовой валюте в base_amount (универсально для любого рынка)
        
        Формат API: size * (10 ** size_decimals)
        
        size_decimals динамически получается из order_book_details для каждого рынка:
        - BTC с size_decimals=5: 0.001 BTC -> 100 (×10⁵, минимальный шаг 0.00001)
        - ETH с size_decimals=4: 0.1 ETH -> 1000 (×10⁴, минимальный шаг 0.0001)
        
        Это делает код универсальным - при смене рынка не требуется изменений.
        """
        multiplier = 10 ** size_decimals
        # Используем round вместо int для правильного округления
        return round(btc * multiplier)
    
    def _price_to_api_format(self, price: float, price_decimals: int) -> int:
        """
        Конвертирует цену в формат API (универсально для любого рынка)
        
        Формат API: price * (10 ** price_decimals)
        
        price_decimals динамически получается из order_book_details для каждого рынка:
        - ETH с price_decimals=2: $4050.00 -> 405000 (×10²)
        - BTC с price_decimals=1: $90800.5 -> 908005 (×10¹)
        - Другие рынки с price_decimals=0: $100 -> 100 (×10⁰)
        
        Это делает код универсальным - при смене рынка не требуется изменений.
        """
        multiplier = 10 ** price_decimals
        return int(price * multiplier)
    
    async def place_market_order(
        self, 
        side: Literal["buy", "sell"], 
        size_btc: float,
        reduce_only: bool = False
    ) -> OrderResult:
        """
        Размещает рыночный ордер
        
        Args:
            side: "buy" или "sell"
            size_btc: Размер ордера в BTC
            reduce_only: Если True, ордер может только уменьшать существующую позицию
            
        Returns:
            OrderResult с результатом операции
        """
        try:
            # Получаем decimals для конвертации
            size_decimals, _ = await self._get_market_decimals()
            
            # Конвертация параметров
            is_ask = (side == "sell")
            base_amount = self._btc_to_base_amount(size_btc, size_decimals)
            client_order_index = self._get_next_order_index()
            
            # Получаем текущую цену для avg_execution_price (худшая приемлемая цена)
            # Для покупки берём цену выше текущей на 5%, для продажи - ниже на 5%
            mark_price = await self.lighter_system.get_mark_price()
            if mark_price is None:
                return OrderResult(
                    success=False,
                    error="Failed to get mark price"
                )
            
            # Для market orders используем price_decimals для конвертации
            _, price_decimals = await self._get_market_decimals()
            
            if side == "buy":
                # Для покупки худшая цена = текущая цена + 5%
                avg_execution_price = self._price_to_api_format(mark_price * 1.05, price_decimals)
            else:
                # Для продажи худшая цена = текущая цена - 5%
                avg_execution_price = self._price_to_api_format(mark_price * 0.95, price_decimals)
            
            logger.info(
                f"Placing market {side} order: size={size_btc} BTC, "
                f"avg_price={avg_execution_price} cents, reduce_only={reduce_only}"
            )
            
            # Создаём рыночный ордер (nonce управляется автоматически через декоратор)
            tx, tx_hash, err = await self.signer_client.create_market_order(
                market_index=self.market_index,
                client_order_index=client_order_index,
                base_amount=base_amount,
                avg_execution_price=avg_execution_price,
                is_ask=is_ask,
                reduce_only=reduce_only,
            )
            
            if err is not None:
                logger.error(f"Market order failed: {err}")
                return OrderResult(
                    success=False,
                    order_id=client_order_index,
                    error=err
                )
            
            logger.info(f"Market order placed: order_id={client_order_index}, tx_hash={tx_hash}")
            return OrderResult(
                success=True,
                order_id=client_order_index,
                tx_hash=tx_hash
            )
            
        except Exception as e:
            logger.error(f"Error placing market order: {e}", exc_info=True)
            return OrderResult(
                success=False,
                error=str(e)
            )
    
    async def place_limit_post_only(
        self,
        side: Literal["buy", "sell"],
        price: float,
        size_btc: float,
        mark_price: Optional[float] = None,
        reduce_only: bool = False
    ) -> OrderResult:
        """
        Размещает лимитный post-only ордер
        
        Args:
            side: "buy" или "sell"
            price: Цена в долларах
            size_btc: Размер ордера в BTC
            mark_price: Текущая mark price для проверки отклонения (опционально)
            reduce_only: Если True, ордер будет только уменьшать позицию, не открывая новую
            
        Returns:
            OrderResult с результатом операции
        """
        try:
            # Получаем mark price для проверки отклонения
            if mark_price is None:
                mark_price = await self.lighter_system.get_mark_price()
                if mark_price is None:
                    return OrderResult(
                        success=False,
                        error="Failed to get mark price"
                    )
            
            # Проверяем отклонение от mark price (обычно биржа ограничивает ~1-2%)
            price_deviation_pct = abs((price - mark_price) / mark_price * 100)
            if price_deviation_pct > 2.0:
                logger.warning(
                    f"Price deviation {price_deviation_pct:.2f}% exceeds typical limit (~2%), "
                    f"order may be rejected. Price: ${price:.2f}, Mark: ${mark_price:.2f}"
                )
            
            # Получаем decimals для конвертации
            size_decimals, price_decimals = await self._get_market_decimals()
            
            # Конвертация параметров
            is_ask = (side == "sell")
            base_amount = self._btc_to_base_amount(size_btc, size_decimals)
            # Округляем цену до price_decimals знаков, затем конвертируем в формат API
            # Формат API: price * (10 ** price_decimals)
            price_rounded = round(price, price_decimals)
            price_api = self._price_to_api_format(price_rounded, price_decimals)
            client_order_index = self._get_next_order_index()
            
            reduce_only_str = " (reduce-only)" if reduce_only else ""
            logger.info(
                f"Placing limit {side} order{reduce_only_str}: size={size_btc} BTC "
                f"(base_amount={base_amount}), price=${price_rounded:.1f} (price_api={price_api})"
            )
            
            # Создаём лимитный ордер (GTT - Good Till Time вместо POST_ONLY)
            # POST_ONLY может не поддерживаться биржей, используем обычный лимитный
            tx, tx_hash, err = await self.signer_client.create_order(
                market_index=self.market_index,
                client_order_index=client_order_index,
                base_amount=base_amount,
                price=price_api,
                is_ask=is_ask,
                order_type=self.signer_client.ORDER_TYPE_LIMIT,
                time_in_force=self.signer_client.ORDER_TIME_IN_FORCE_GOOD_TILL_TIME,
                reduce_only=reduce_only,
                trigger_price=0,
            )
            
            if err is not None:
                logger.error(f"Limit order failed: {err}")
                return OrderResult(
                    success=False,
                    order_id=client_order_index,
                    error=err
                )
            
            logger.info(f"Limit order placed: order_id={client_order_index}, tx_hash={tx_hash}")
            return OrderResult(
                success=True,
                order_id=client_order_index,
                tx_hash=tx_hash
            )
            
        except Exception as e:
            logger.error(f"Error placing limit post-only order: {e}", exc_info=True)
            return OrderResult(
                success=False,
                error=str(e)
            )
    
    async def cancel_order(self, order_id: int) -> OrderResult:
        """
        Отменяет конкретный ордер по ID
        
        Args:
            order_id: ID ордера для отмены
            
        Returns:
            OrderResult с результатом операции
        """
        try:
            logger.info(f"Cancelling order {order_id}")
            
            tx_info, api_response, err = await self.signer_client.cancel_order(
                order_id=order_id
            )
            
            if err is not None:
                logger.error(f"Cancel order {order_id} failed: {err}")
                return OrderResult(
                    success=False,
                    error=str(err)
                )
            
            logger.info(f"Order {order_id} cancelled")
            return OrderResult(success=True)
            
        except Exception as e:
            logger.error(f"Cancel order exception: {e}")
            return OrderResult(
                success=False,
                error=str(e)
            )
    
    async def cancel_all(self) -> OrderResult:
        """
        Отменяет все активные ордера по аккаунту
        
        Returns:
            OrderResult с результатом операции
        """
        try:
            logger.info("Cancelling all orders")
            
            # Отменяем все ордера немедленно (nonce управляется автоматически через декоратор)
            tx_info, api_response, err = await self.signer_client.cancel_all_orders(
                time_in_force=self.signer_client.CANCEL_ALL_TIF_IMMEDIATE,
                timestamp_ms=0,
            )
            
            if err is not None:
                logger.error(f"Cancel all orders failed: {err}")
                return OrderResult(
                    success=False,
                    error=err
                )
            
            # Извлекаем tx_hash из ответа, если доступен
            tx_hash = None
            if api_response is not None and hasattr(api_response, 'tx_hash'):
                tx_hash = api_response.tx_hash
            
            logger.info(f"All orders cancelled: tx_hash={tx_hash}")
            return OrderResult(
                success=True,
                tx_hash=tx_hash
            )
            
        except Exception as e:
            logger.error(f"Error cancelling all orders: {e}", exc_info=True)
            return OrderResult(
                success=False,
                error=str(e)
            )

