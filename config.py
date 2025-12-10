# -*- coding: utf-8 -*-
"""
配置檔案 - 存放所有設定參數
"""

import os
from dotenv import load_dotenv

# 載入 .env 檔案
load_dotenv()

# ============== Google API 設定 ==============
# Google 服務帳號金鑰檔案路徑
GOOGLE_SERVICE_ACCOUNT_FILE = os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", "credentials.json")

# Google Drive 資料夾 ID (若要指定特定資料夾)
GOOGLE_DRIVE_FOLDER_ID = os.getenv("GOOGLE_DRIVE_FOLDER_ID", "")

# Google API 權限範圍
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets.readonly",
    "https://www.googleapis.com/auth/drive.readonly"
]

# ============== 時間設定 ==============
# 時間窗口設定 (分鐘)
MIN_TIME_DIFF_MINUTES = 10  # 最小時間差 (不要太近)
MAX_TIME_DIFF_MINUTES = 30  # 最大時間差 (不要太遠)

# 檢查間隔 (秒)
CHECK_INTERVAL_SECONDS = 180  # 每3分鐘檢查一次

# 程式重啟間隔 (秒)
RESTART_INTERVAL_SECONDS = 14 * 24 * 60 * 60  # 每兩週重啟一次 (14天)

# 時區設定
TIMEZONE = "Asia/Taipei"

# ============== Telegram 設定 ==============
# Telegram Bot Token
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

# 各縣市對應的 Telegram Chat ID
# 格式: {縣市名稱: chat_id}
TELEGRAM_CHAT_IDS = {
    # 範例:
    # "雲林縣": "-1001234567890",
    # "嘉義縣": "-1001234567891",
    # "台南市": "-1001234567892",
}

# 從環境變數載入 chat_ids (格式: 縣市1:chat_id1,縣市2:chat_id2)
_chat_ids_env = os.getenv("TELEGRAM_CHAT_IDS", "")
if _chat_ids_env:
    for item in _chat_ids_env.split(","):
        if ":" in item:
            county, chat_id = item.split(":", 1)
            TELEGRAM_CHAT_IDS[county.strip()] = chat_id.strip()

# 預設 Chat ID (當縣市找不到對應 chat_id 時使用)
DEFAULT_TELEGRAM_CHAT_ID = os.getenv("DEFAULT_TELEGRAM_CHAT_ID", "")

# ============== 檔案路徑設定 ==============
# 資料目錄
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

# 日誌目錄
LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")

# 已處理檔案記錄檔
PROCESSED_FILES_LOG = os.path.join(DATA_DIR, "processed_files.json")

# 錯誤日誌檔案
ERROR_LOG_FILE = os.path.join(LOG_DIR, "error.log")

# 應用程式日誌檔案
APP_LOG_FILE = os.path.join(LOG_DIR, "app.log")

# ============== 檔名解析設定 ==============
# 檔名格式範例: (填覆結果)雲林縣政府東南方  16.9  公里 (位於雲林縣古坑鄉)，時間 2025-11-21 08:27:03之地震巡察回報
# 用於提取縣市的正規表達式
FILENAME_COUNTY_PATTERN = r"位於([\u4e00-\u9fa5]+縣|[\u4e00-\u9fa5]+市)"

# 用於提取時間的正規表達式
FILENAME_TIME_PATTERN = r"時間\s*(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})"

# ============== 表格欄位設定 ==============
# 單位欄位表頭的識別關鍵字
UNIT_COLUMN_KEYWORD = "單位"

# 用於從表頭提取應填寫單位的正規表達式
UNIT_HEADER_PATTERN = r"單位\s*\((.*?)\)"

# 確保目錄存在
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)
