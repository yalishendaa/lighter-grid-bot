#!/usr/bin/env python3
"""
Проверка открытых позиций и ордеров
Exit codes: 0 = чисто, 1 = есть позиции/ордера, 2 = ошибка
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config
from lighter_bot.lighter_system import LighterSystem


async def check_positions_and_orders():
    lighter_system = LighterSystem()
    
    try:
        if not await lighter_system.check_health():
            print("❌ Не удалось подключиться к API")
            return 2
        
        account_info = await lighter_system.account_api.account(
            by="index",
            value=str(config.ACCOUNT_INDEX)
        )
        
        if not account_info or not account_info.accounts:
            print("❌ Аккаунт не найден")
            return 2
        
        account = account_info.accounts[0]
        
        # Проверяем позиции
        positions = []
        if hasattr(account, 'positions') and account.positions:
            for pos in account.positions:
                size = float(pos.position)
                if size != 0:
                    entry = float(pos.avg_entry_price)
                    positions.append((pos.symbol, size, entry))
        
        # Проверяем ордера
        orders = []
        try:
            orders_response = await lighter_system.order_api.account_active_orders(
                account_index=config.ACCOUNT_INDEX,
                market_id=config.MARKET_INDEX
            )
            
            if orders_response and hasattr(orders_response, 'orders') and orders_response.orders:
                for order in orders_response.orders:
                    side = "SELL" if order.is_ask else "BUY"
                    price = float(order.price)
                    orders.append((order.client_order_index, side, price))
        except:
            pass
        
        await lighter_system.close()
        
        # Вывод
        if positions:
            print("📊 Позиции:")
            for symbol, size, entry in positions:
                direction = "LONG" if size > 0 else "SHORT"
                print(f"   {symbol}: {direction} {abs(size):.5f} @ ${entry:.2f}")
        
        if orders:
            print(f"📝 Ордера ({len(orders)}):")
            # Сортируем по цене (от низкой к высокой)
            orders.sort(key=lambda x: x[2])
            for order_id, side, price in orders:
                print(f"   {side:4s} @ ${price:10.2f} (id={order_id})")
        
        if not positions and not orders:
            print("✅ Нет открытых позиций и ордеров")
            return 0
        
        return 1
            
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        await lighter_system.close()
        return 2


if __name__ == "__main__":
    exit_code = asyncio.run(check_positions_and_orders())
    sys.exit(exit_code)
