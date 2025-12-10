# -*- coding: utf-8 -*-
"""
Telegram 通知模組 - 負責發送 Telegram 訊息
"""

import asyncio
import logging
from typing import Dict, Set, List

from telegram import Bot
from telegram.error import TelegramError

import config

logger = logging.getLogger(__name__)


class TelegramNotifier:
    """Telegram 訊息發送器"""
    
    def __init__(self):
        """初始化 Telegram Bot"""
        self.bot = None
        self._initialize_bot()
    
    def _initialize_bot(self):
        """初始化 Bot 連線"""
        if not config.TELEGRAM_BOT_TOKEN:
            logger.warning("未設定 TELEGRAM_BOT_TOKEN，Telegram 通知功能將無法使用")
            return
        
        try:
            self.bot = Bot(token=config.TELEGRAM_BOT_TOKEN)
            logger.info("Telegram Bot 初始化成功")
        except Exception as e:
            logger.error(f"Telegram Bot 初始化失敗: {e}")
            raise
    
    def _get_chat_id(self, county: str) -> str:
        """
        取得縣市對應的 Chat ID
        
        Args:
            county: 縣市名稱
            
        Returns:
            str: Chat ID
        """
        # 先查找完全匹配
        if county in config.TELEGRAM_CHAT_IDS:
            return config.TELEGRAM_CHAT_IDS[county]
        
        # 嘗試部分匹配 (例如 "雲林縣古坑鄉" 匹配 "雲林縣")
        for key, chat_id in config.TELEGRAM_CHAT_IDS.items():
            if key in county or county in key:
                return chat_id
        
        # 使用預設 Chat ID
        if config.DEFAULT_TELEGRAM_CHAT_ID:
            return config.DEFAULT_TELEGRAM_CHAT_ID
        
        return None
    
    def _format_message(self, county: str, unfilled_units: Set[str], sheet_times: List[str]) -> str:
        """
        格式化通知訊息
        
        Args:
            county: 縣市名稱
            unfilled_units: 未填寫的單位集合
            sheet_times: 相關表單的時間列表
            
        Returns:
            str: 格式化後的訊息
        """
        # 取得最早的時間作為顯示時間
        times_display = ", ".join(sorted(set(sheet_times)))
        units_display = "、".join(sorted(unfilled_units))
        
        message = (
            f"⚠️ 地震巡察回報提醒\n\n"
            f"📍 {county}\n"
            f"🕐 時間: {times_display}\n\n"
            f"❌ 未填寫單位:\n{units_display}\n\n"
            f"📝 請儘速填寫！"
        )
        
        return message
    
    async def _send_message_async(self, chat_id: str, message: str) -> bool:
        """
        異步發送訊息
        
        Args:
            chat_id: Telegram Chat ID
            message: 訊息內容
            
        Returns:
            bool: 是否發送成功
        """
        try:
            await self.bot.send_message(
                chat_id=chat_id,
                text=message,
                parse_mode=None  # 純文字格式
            )
            return True
        except TelegramError as e:
            logger.error(f"發送 Telegram 訊息失敗 (chat_id: {chat_id}): {e}")
            return False
    
    def send_notification(self, county: str, unfilled_units: Set[str], sheet_times: List[str]) -> bool:
        """
        發送通知訊息
        
        Args:
            county: 縣市名稱
            unfilled_units: 未填寫的單位集合
            sheet_times: 相關表單的時間列表
            
        Returns:
            bool: 是否發送成功
        """
        if not self.bot:
            logger.warning("Telegram Bot 未初始化，無法發送訊息")
            return False
        
        chat_id = self._get_chat_id(county)
        if not chat_id:
            logger.warning(f"找不到 {county} 對應的 Chat ID，無法發送訊息")
            return False
        
        message = self._format_message(county, unfilled_units, sheet_times)
        
        try:
            # 執行異步發送
            result = asyncio.get_event_loop().run_until_complete(
                self._send_message_async(chat_id, message)
            )
            
            if result:
                logger.info(f"成功發送通知到 {county} (chat_id: {chat_id})")
            
            return result
            
        except RuntimeError:
            # 如果沒有事件循環，創建新的
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                result = loop.run_until_complete(
                    self._send_message_async(chat_id, message)
                )
                if result:
                    logger.info(f"成功發送通知到 {county} (chat_id: {chat_id})")
                return result
            finally:
                loop.close()
    
    def send_notifications(self, results: Dict[str, Dict]) -> Dict[str, bool]:
        """
        批量發送通知
        
        Args:
            results: 按縣市整合的結果
                {
                    "雲林縣": {
                        "unfilled_units": {"單位A", "單位B"},
                        "sheet_times": ["2025-11-21 08:27:03"]
                    }
                }
                
        Returns:
            Dict[str, bool]: 每個縣市的發送結果
        """
        send_results = {}
        
        for county, data in results.items():
            unfilled_units = data.get('unfilled_units', set())
            sheet_times = data.get('sheet_times', [])
            
            if unfilled_units:  # 只有有未填寫單位時才發送
                send_results[county] = self.send_notification(
                    county, unfilled_units, sheet_times
                )
            else:
                logger.info(f"{county} 沒有未填寫的單位，跳過通知")
                send_results[county] = True
        
        return send_results
