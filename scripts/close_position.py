#!/usr/bin/env python3
"""
Закрытие открытой позиции по рыночной цене
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config
from lighter_bot.lighter_system import LighterSystem
from lighter_bot.trading_client import TradingClient


async def close_position():
    """Закрывает открытую позицию рыночным ордером"""
    lighter_system = LighterSystem()
    
    try:
        if not await lighter_system.check_health():
            print("ERROR: Cannot connect to Lighter API")
            return 1
        
        # Получаем информацию об аккаунте и позициях
        account_info = await lighter_system.account_api.account(
            by="index",
            value=str(config.ACCOUNT_INDEX)
        )
        
        if not account_info or not account_info.accounts:
            print("ERROR: Account not found")
            return 1
        
        account = account_info.accounts[0]
        
        # Ищем открытую позицию для нашего рынка
        position_size = 0
        for pos in account.positions:
            if pos.market_id == config.MARKET_INDEX:
                position_size = float(pos.position)
                break
        
        if position_size == 0:
            print("INFO: No open position to close")
            await lighter_system.close()
            return 0
        
        # Определяем направление закрытия
        if position_size > 0:
            # Long позиция - закрываем продажей
            side = "sell"
            size_btc = abs(position_size)
        else:
            # Short позиция - закрываем покупкой
            side = "buy"
            size_btc = abs(position_size)
        
        print(f"INFO: Closing position: {position_size} BTC (placing {side} market order)")
        
        trading_client = TradingClient(lighter_system)
        
        # Размещаем рыночный ордер для закрытия
        result = await trading_client.place_market_order(
            side=side,
            size_btc=size_btc,
            reduce_only=True
        )
        
        if result.success:
            print(f"SUCCESS: Position closed, order_id: {result.order_id}")
            await lighter_system.close()
            return 0
        else:
            print(f"ERROR: {result.error}")
            await lighter_system.close()
            return 1
            
    except Exception as e:
        print(f"ERROR: {e}")
        await lighter_system.close()
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(close_position())
    sys.exit(exit_code)

