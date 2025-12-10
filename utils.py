# -*- coding: utf-8 -*-
"""
工具函數模組 - 提供通用功能
"""

import os
import json
import logging
import logging.handlers
from datetime import datetime
from typing import Set

import pytz
import colorlog

import config


def setup_logging() -> logging.Logger:
    """
    設定日誌系統
    
    Returns:
        logging.Logger: 根日誌記錄器
    """
    # 確保日誌目錄存在
    os.makedirs(config.LOG_DIR, exist_ok=True)
    
    # 建立根日誌記錄器
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)
    
    # 清除現有的處理器
    root_logger.handlers = []
    
    # ===== 控制台處理器 (彩色輸出) =====
    console_handler = colorlog.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_formatter = colorlog.ColoredFormatter(
        '%(log_color)s%(asctime)s [%(levelname)s] %(name)s: %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
        log_colors={
            'DEBUG': 'cyan',
            'INFO': 'green',
            'WARNING': 'yellow',
            'ERROR': 'red',
            'CRITICAL': 'red,bg_white',
        }
    )
    console_handler.setFormatter(console_formatter)
    root_logger.addHandler(console_handler)
    
    # ===== 應用程式日誌檔案處理器 =====
    app_file_handler = logging.handlers.RotatingFileHandler(
        config.APP_LOG_FILE,
        maxBytes=10*1024*1024,  # 10MB
        backupCount=5,
        encoding='utf-8'
    )
    app_file_handler.setLevel(logging.DEBUG)
    app_file_formatter = logging.Formatter(
        '%(asctime)s [%(levelname)s] %(name)s: %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    app_file_handler.setFormatter(app_file_formatter)
    root_logger.addHandler(app_file_handler)
    
    # ===== 錯誤日誌檔案處理器 (只記錄錯誤) =====
    error_file_handler = logging.handlers.RotatingFileHandler(
        config.ERROR_LOG_FILE,
        maxBytes=10*1024*1024,  # 10MB
        backupCount=5,
        encoding='utf-8'
    )
    error_file_handler.setLevel(logging.ERROR)
    error_file_formatter = logging.Formatter(
        '%(asctime)s [%(levelname)s] %(name)s: %(message)s\n'
        'File: %(pathname)s:%(lineno)d\n'
        'Function: %(funcName)s\n',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    error_file_handler.setFormatter(error_file_formatter)
    root_logger.addHandler(error_file_handler)
    
    return root_logger


def load_processed_files() -> Set[str]:
    """
    載入已處理檔案記錄
    
    Returns:
        Set[str]: 已處理的檔案名稱集合
    """
    logger = logging.getLogger(__name__)
    
    try:
        if os.path.exists(config.PROCESSED_FILES_LOG):
            with open(config.PROCESSED_FILES_LOG, 'r', encoding='utf-8') as f:
                data = json.load(f)
                processed = set(data.get('processed_files', []))
                logger.info(f"載入 {len(processed)} 個已處理檔案記錄")
                return processed
    except Exception as e:
        logger.error(f"載入已處理檔案記錄失敗: {e}")
    
    return set()


def save_processed_files(processed_files: Set[str]):
    """
    儲存已處理檔案記錄
    
    Args:
        processed_files: 已處理的檔案名稱集合
    """
    logger = logging.getLogger(__name__)
    
    try:
        # 確保目錄存在
        os.makedirs(os.path.dirname(config.PROCESSED_FILES_LOG), exist_ok=True)
        
        data = {
            'processed_files': list(processed_files),
            'last_updated': datetime.now(pytz.timezone(config.TIMEZONE)).isoformat()
        }
        
        with open(config.PROCESSED_FILES_LOG, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        logger.debug(f"已儲存 {len(processed_files)} 個已處理檔案記錄")
        
    except Exception as e:
        logger.error(f"儲存已處理檔案記錄失敗: {e}")
        raise


def add_processed_files(new_files: list):
    """
    新增已處理檔案到記錄
    
    Args:
        new_files: 新處理的檔案名稱列表
    """
    if not new_files:
        return
    
    processed = load_processed_files()
    processed.update(new_files)
    save_processed_files(processed)


def get_current_time() -> datetime:
    """
    取得當前時間 (帶時區)
    
    Returns:
        datetime: 當前時間
    """
    return datetime.now(pytz.timezone(config.TIMEZONE))


def format_timedelta(seconds: float) -> str:
    """
    格式化時間差
    
    Args:
        seconds: 秒數
        
    Returns:
        str: 格式化後的時間字串
    """
    if seconds < 60:
        return f"{seconds:.0f} 秒"
    elif seconds < 3600:
        minutes = seconds / 60
        return f"{minutes:.1f} 分鐘"
    elif seconds < 86400:
        hours = seconds / 3600
        return f"{hours:.1f} 小時"
    else:
        days = seconds / 86400
        return f"{days:.1f} 天"


def cleanup_old_processed_files(max_age_days: int = 30):
    """
    清理過舊的已處理檔案記錄
    
    由於檔名包含時間資訊，可以解析並清理超過指定天數的記錄
    
    Args:
        max_age_days: 最大保留天數
    """
    import re
    logger = logging.getLogger(__name__)
    
    processed = load_processed_files()
    if not processed:
        return
    
    now = get_current_time()
    cleaned = set()
    removed_count = 0
    
    for filename in processed:
        try:
            # 嘗試從檔名提取時間
            time_match = re.search(config.FILENAME_TIME_PATTERN, filename)
            if time_match:
                time_str = time_match.group(1)
                file_time = datetime.strptime(time_str, "%Y-%m-%d %H:%M:%S")
                file_time = pytz.timezone(config.TIMEZONE).localize(file_time)
                
                # 計算時間差
                age_days = (now - file_time).days
                
                if age_days <= max_age_days:
                    cleaned.add(filename)
                else:
                    removed_count += 1
            else:
                # 無法解析時間的保留
                cleaned.add(filename)
                
        except Exception:
            # 解析失敗的保留
            cleaned.add(filename)
    
    if removed_count > 0:
        save_processed_files(cleaned)
        logger.info(f"已清理 {removed_count} 個超過 {max_age_days} 天的記錄")
