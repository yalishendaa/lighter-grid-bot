"""
Класс для работы с Lighter API
"""
import logging
import lighter
from lighter.configuration import Configuration
from typing import Optional, Dict

import config


logger = logging.getLogger(__name__)


class LighterSystem:
    """Класс для подключения к Lighter и получения данных"""
    
    def __init__(self):
        """Инициализация ApiClient и SignerClient"""
        self.api_client = lighter.ApiClient(
            configuration=Configuration(host=config.BASE_URL)
        )
        
        # Инициализация SignerClient с одним API ключом
        api_private_keys = {config.API_KEY_INDEX: config.API_KEY_PRIVATE_KEY}
        self.signer_client = lighter.SignerClient(
            url=config.BASE_URL,
            account_index=config.ACCOUNT_INDEX,
            api_private_keys=api_private_keys,
        )
        
        self.account_api = lighter.AccountApi(self.api_client)
        self.order_api = lighter.OrderApi(self.api_client)
        
    async def check_health(self) -> bool:
        """
        Проверка подключения и получение данных аккаунта
        
        Returns:
            bool: True если подключение успешно, False иначе
        """
        try:
            # Проверка SignerClient
            err = self.signer_client.check_client()
            if err is not None:
                logger.error(f"SignerClient check failed: {err}")
                return False
            
            # Получение данных аккаунта
            account_response = await self.account_api.account(
                by="index",
                value=str(config.ACCOUNT_INDEX)
            )
            
            if account_response.accounts:
                account = account_response.accounts[0]
                logger.info("connected to lighter")
                logger.info(f"Account Index: {account.index}")
                logger.info(f"Total Asset Value: {account.total_asset_value}")
                logger.info(f"Collateral: {account.collateral}")
                logger.info(f"Available Balance: {account.available_balance}")
                
                # Вывод балансов (assets)
                if account.assets:
                    logger.info("Balances:")
                    for asset in account.assets:
                        logger.info(f"  Asset {asset.asset_id}: {asset.amount}")
                
                return True
            else:
                logger.error("No account found")
                return False
                
        except Exception as e:
            logger.error(f"Health check failed: {e}", exc_info=True)
            return False
    
    async def get_mark_price(self, market_id: Optional[int] = None) -> Optional[float]:
        """
        Получение текущего mark price для рынка
        
        Args:
            market_id: ID рынка (по умолчанию из config.MARKET_INDEX)
            
        Returns:
            float: Mark price или None в случае ошибки
        """
        if market_id is None:
            market_id = config.MARKET_INDEX
        
        try:
            # Сначала пробуем получить через order_book_details
            order_book_details = await self.order_api.order_book_details(market_id=market_id)
            
            # Ищем нужный рынок в списке perpetual markets
            for perp_detail in order_book_details.order_book_details:
                if perp_detail.market_id == market_id:
                    # Пытаемся получить mark_price из additional_properties
                    mark_price = None
                    
                    # Проверяем additional_properties на наличие mark_price
                    if hasattr(perp_detail, 'additional_properties') and perp_detail.additional_properties:
                        mark_price = perp_detail.additional_properties.get('mark_price')
                    
                    # Если mark_price не найден, используем last_trade_price как приближение
                    if mark_price is None:
                        mark_price = perp_detail.last_trade_price
                        logger.info(f"Using last_trade_price as mark price: {mark_price}")
                    else:
                        # Преобразуем строку в float, если нужно
                        if isinstance(mark_price, str):
                            mark_price = float(mark_price)
                    
                    logger.info(f"Mark price for market {market_id}: {mark_price}")
                    return float(mark_price)
            
            logger.warning(f"Market {market_id} not found in order book details, trying exchange_stats")
            
            # Если не нашли в order_book_details, пробуем через exchange_stats
            exchange_stats = await self.order_api.exchange_stats()
            # В exchange_stats нет прямого доступа к mark_price для конкретного рынка
            # Используем last_trade_price из order_book_details как fallback
            
            logger.error(f"Could not get mark price for market {market_id}")
            return None
            
        except Exception as e:
            logger.error(f"Failed to get mark price: {e}", exc_info=True)
            return None
    
    async def close(self):
        """Закрытие соединений"""
        await self.api_client.close()
        await self.signer_client.close()

