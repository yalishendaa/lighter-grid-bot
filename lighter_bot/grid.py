"""
Логика построения грид-сетки ордеров
"""
import logging
from typing import List, Tuple
from dataclasses import dataclass

import config


logger = logging.getLogger(__name__)


@dataclass
class GridLevel:
    """Уровень сетки"""
    price: float
    side: str  # "buy" или "sell"
    size_btc: float


class GridBuilder:
    """Построитель грид-сетки ордеров"""
    
    @staticmethod
    def build_grid(mark_price: float) -> List[GridLevel]:
        """
        Строит список уровней грид-сетки на основе текущего mark price
        
        Args:
            mark_price: Текущая mark price
            
        Returns:
            Список уровней GridLevel отсортированный по цене (снизу вверх)
        """
        levels: List[GridLevel] = []
        
        # Buy ордера ниже центра
        if config.GRID_NUM_BUY_LEVELS > 0:
            buy_step_pct = config.GRID_RANGE_PCT / config.GRID_NUM_BUY_LEVELS
            for i in range(1, config.GRID_NUM_BUY_LEVELS + 1):
                price = mark_price * (1 - buy_step_pct * i / 100)
                levels.append(GridLevel(
                    price=price,
                    side="buy",
                    size_btc=config.ORDER_SIZE_BTC
                ))
        
        # Sell ордера выше центра
        if config.GRID_NUM_SELL_LEVELS > 0:
            sell_step_pct = config.GRID_RANGE_PCT / config.GRID_NUM_SELL_LEVELS
            for i in range(1, config.GRID_NUM_SELL_LEVELS + 1):
                price = mark_price * (1 + sell_step_pct * i / 100)
                levels.append(GridLevel(
                    price=price,
                    side="sell",
                    size_btc=config.ORDER_SIZE_BTC
                ))
        
        # Сортируем по цене (снизу вверх)
        levels.sort(key=lambda x: x.price)
        
        # Логирование с учётом того, что количество buy/sell может быть разным
        min_price = min(level.price for level in levels) if levels else mark_price
        max_price = max(level.price for level in levels) if levels else mark_price
        
        logger.info(
            f"Built grid: {len(levels)} levels "
            f"({config.GRID_NUM_BUY_LEVELS} buy + {config.GRID_NUM_SELL_LEVELS} sell), "
            f"range: ${min_price:.2f} - ${max_price:.2f}, "
            f"mark: ${mark_price:.2f}"
        )
        
        return levels

