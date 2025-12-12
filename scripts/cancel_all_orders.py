#!/usr/bin/env python3
"""
Отмена всех активных ордеров
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config
from lighter_bot.lighter_system import LighterSystem
from lighter_bot.trading_client import TradingClient


async def cancel_all_orders():
    """Отменяет все активные ордера"""
    lighter_system = LighterSystem()
    
    try:
        if not await lighter_system.check_health():
            print("ERROR: Cannot connect to Lighter API")
            return 1
        
        trading_client = TradingClient(lighter_system)
        result = await trading_client.cancel_all()
        
        if result.success:
            print("SUCCESS: All orders cancelled")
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
    exit_code = asyncio.run(cancel_all_orders())
    sys.exit(exit_code)

