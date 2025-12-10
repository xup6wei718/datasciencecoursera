#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
地震巡察回報監控程式

功能：
1. 定期檢查 Google Drive 中近 10~30 分鐘的地震巡察回報表單
2. 解析表單檔名取得縣市和時間資訊
3. 讀取表單內容，找出未填寫的單位
4. 透過 Telegram 發送提醒通知
5. 記錄已處理的檔案避免重複通知
6. 每兩週自動重啟

作者：自動生成
日期：2024
"""

import os
import sys
import time
import signal
import logging
from datetime import datetime

import pytz

import config
from utils import (
    setup_logging,
    load_processed_files,
    add_processed_files,
    get_current_time,
    format_timedelta,
    cleanup_old_processed_files
)
from google_sheets_handler import GoogleSheetsHandler
from telegram_notifier import TelegramNotifier

# 全域變數
logger = None
running = True
start_time = None


def signal_handler(signum, frame):
    """處理終止訊號"""
    global running
    logger.info(f"收到終止訊號 {signum}，準備停止程式...")
    running = False


def check_restart_needed() -> bool:
    """
    檢查是否需要重啟程式
    
    Returns:
        bool: 是否需要重啟
    """
    global start_time
    
    if start_time is None:
        return False
    
    elapsed = (datetime.now() - start_time).total_seconds()
    
    if elapsed >= config.RESTART_INTERVAL_SECONDS:
        logger.info(f"程式已運行 {format_timedelta(elapsed)}，達到重啟時間")
        return True
    
    return False


def perform_check(sheets_handler: GoogleSheetsHandler, notifier: TelegramNotifier):
    """
    執行一次檢查
    
    Args:
        sheets_handler: Google Sheets 處理器
        notifier: Telegram 通知器
    """
    logger.info("=" * 50)
    logger.info("開始執行檢查...")
    
    try:
        # 載入已處理檔案記錄
        processed_files = load_processed_files()
        logger.info(f"已載入 {len(processed_files)} 個已處理檔案記錄")
        
        # 取得近期的表單
        recent_sheets = sheets_handler.get_recent_sheets()
        
        if not recent_sheets:
            logger.info("沒有找到符合時間條件的表單")
            return
        
        # 過濾掉已處理的表單
        new_sheets = [s for s in recent_sheets if s['name'] not in processed_files]
        
        if not new_sheets:
            logger.info("所有表單都已處理過")
            return
        
        logger.info(f"找到 {len(new_sheets)} 個新表單需要處理")
        
        # 處理表單
        results, newly_processed = sheets_handler.process_sheets(new_sheets, processed_files)
        
        # 儲存新處理的檔案記錄
        if newly_processed:
            add_processed_files(newly_processed)
            logger.info(f"已記錄 {len(newly_processed)} 個新處理的檔案")
        
        # 發送通知
        if results:
            logger.info(f"準備發送 {len(results)} 個縣市的通知")
            send_results = notifier.send_notifications(results)
            
            # 統計發送結果
            success_count = sum(1 for v in send_results.values() if v)
            fail_count = len(send_results) - success_count
            
            logger.info(f"通知發送完成 - 成功: {success_count}, 失敗: {fail_count}")
        else:
            logger.info("沒有需要通知的未填寫單位")
        
    except Exception as e:
        logger.error(f"執行檢查時發生錯誤: {e}", exc_info=True)


def main():
    """主程式入口"""
    global logger, running, start_time
    
    # 設定日誌
    logger = setup_logging()
    logger = logging.getLogger(__name__)
    
    logger.info("=" * 60)
    logger.info("地震巡察回報監控程式啟動")
    logger.info("=" * 60)
    
    # 記錄啟動時間
    start_time = datetime.now()
    logger.info(f"啟動時間: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"檢查間隔: {config.CHECK_INTERVAL_SECONDS} 秒")
    logger.info(f"重啟間隔: {format_timedelta(config.RESTART_INTERVAL_SECONDS)}")
    logger.info(f"時間窗口: {config.MIN_TIME_DIFF_MINUTES} ~ {config.MAX_TIME_DIFF_MINUTES} 分鐘")
    
    # 設定訊號處理
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # 初始化服務
    try:
        logger.info("正在初始化 Google Sheets 處理器...")
        sheets_handler = GoogleSheetsHandler()
        
        logger.info("正在初始化 Telegram 通知器...")
        notifier = TelegramNotifier()
        
    except Exception as e:
        logger.error(f"初始化服務失敗: {e}", exc_info=True)
        sys.exit(1)
    
    # 啟動時清理舊記錄
    logger.info("清理舊的已處理檔案記錄...")
    cleanup_old_processed_files(max_age_days=30)
    
    # 主循環
    check_count = 0
    
    while running:
        try:
            check_count += 1
            logger.info(f"第 {check_count} 次檢查")
            
            # 執行檢查
            perform_check(sheets_handler, notifier)
            
            # 檢查是否需要重啟
            if check_restart_needed():
                logger.info("準備重啟程式...")
                running = False
                # 使用非零退出碼觸發重啟
                # 可以搭配 systemd 或 supervisor 的自動重啟機制
                os.execv(sys.executable, [sys.executable] + sys.argv)
            
            # 等待下次檢查
            if running:
                next_check = get_current_time()
                logger.info(f"下次檢查時間: {config.CHECK_INTERVAL_SECONDS} 秒後")
                
                # 分段等待，以便能即時響應停止訊號
                wait_time = config.CHECK_INTERVAL_SECONDS
                while wait_time > 0 and running:
                    sleep_time = min(wait_time, 10)  # 每次最多等待10秒
                    time.sleep(sleep_time)
                    wait_time -= sleep_time
                    
        except Exception as e:
            logger.error(f"主循環發生錯誤: {e}", exc_info=True)
            # 發生錯誤後等待一段時間再繼續
            if running:
                time.sleep(30)
    
    logger.info("程式已停止")


if __name__ == "__main__":
    main()
