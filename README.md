# 地震巡察回報監控程式

自動監控 Google Drive 中的地震巡察回報表單，偵測未填寫的單位並透過 Telegram 發送提醒通知。

## 功能特點

- 📊 **自動監控** - 每 3 分鐘自動檢查 Google Drive 中的表單
- 🕐 **時間窗口過濾** - 只處理 10~30 分鐘前建立的表單（避免太新或太舊）
- 📝 **智能解析** - 自動解析表單檔名中的縣市和時間資訊
- 🔍 **未填寫偵測** - 比對表頭中的預期單位與實際填寫內容
- 📱 **Telegram 通知** - 按縣市分組發送提醒訊息
- 📋 **重複過濾** - 記錄已處理的檔案，避免重複通知
- 🔄 **自動重啟** - 每兩週自動重啟程式
- 📁 **完整日誌** - 分離的應用程式日誌和錯誤日誌

## 目錄結構

```
├── main.py                    # 主程式
├── config.py                  # 配置檔案
├── google_sheets_handler.py   # Google Sheets 處理模組
├── telegram_notifier.py       # Telegram 通知模組
├── utils.py                   # 工具函數
├── requirements.txt           # Python 套件依賴
├── .env.example              # 環境變數範本
├── credentials.json          # Google 服務帳號金鑰 (需自行建立)
├── data/                     # 資料目錄
│   └── processed_files.json  # 已處理檔案記錄
└── logs/                     # 日誌目錄
    ├── app.log              # 應用程式日誌
    └── error.log            # 錯誤日誌
```

## 安裝步驟

### 1. 安裝 Python 套件

```bash
pip install -r requirements.txt
```

### 2. 設定 Google API

1. 前往 [Google Cloud Console](https://console.cloud.google.com/)
2. 建立新專案或選擇現有專案
3. 啟用 **Google Sheets API** 和 **Google Drive API**
4. 建立**服務帳號** (Service Account)
5. 下載服務帳號的 JSON 金鑰檔案，命名為 `credentials.json` 放在專案根目錄
6. **重要**：將服務帳號的電子郵件地址加入到 Google Drive 資料夾的共用對象中（給予「檢視者」權限即可）

### 3. 設定 Telegram Bot

1. 在 Telegram 中找到 [@BotFather](https://t.me/BotFather)
2. 發送 `/newbot` 建立新的 Bot
3. 取得 Bot Token
4. 將 Bot 加入到目標群組或頻道
5. 取得 Chat ID：
   - 對於群組：將 Bot 加入群組後，訪問 `https://api.telegram.org/bot<TOKEN>/getUpdates` 查看 chat id
   - 或使用 [@userinfobot](https://t.me/userinfobot) 取得個人 Chat ID

### 4. 設定環境變數

複製 `.env.example` 為 `.env` 並填入設定：

```bash
cp .env.example .env
```

編輯 `.env` 檔案：

```env
# Google 服務帳號金鑰檔案路徑
GOOGLE_SERVICE_ACCOUNT_FILE=credentials.json

# Google Drive 資料夾 ID (選填)
GOOGLE_DRIVE_FOLDER_ID=

# Telegram Bot Token
TELEGRAM_BOT_TOKEN=123456789:ABCdefGHIjklMNOpqrSTUvwxYZ

# 各縣市對應的 Telegram Chat ID
TELEGRAM_CHAT_IDS=雲林縣:-1001234567890,嘉義縣:-1001234567891

# 預設 Chat ID
DEFAULT_TELEGRAM_CHAT_ID=-1001234567890
```

## 使用方式

### 直接執行

```bash
python main.py
```

### 使用 nohup 背景執行

```bash
nohup python main.py > /dev/null 2>&1 &
```

### 使用 systemd (推薦)

建立服務檔案 `/etc/systemd/system/earthquake-monitor.service`：

```ini
[Unit]
Description=Earthquake Report Monitor
After=network.target

[Service]
Type=simple
User=your_username
WorkingDirectory=/path/to/project
ExecStart=/usr/bin/python3 /path/to/project/main.py
Restart=always
RestartSec=10
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
```

啟用並啟動服務：

```bash
sudo systemctl daemon-reload
sudo systemctl enable earthquake-monitor
sudo systemctl start earthquake-monitor
```

查看服務狀態：

```bash
sudo systemctl status earthquake-monitor
```

查看日誌：

```bash
journalctl -u earthquake-monitor -f
```

## 表單格式說明

### 檔名格式

程式會解析以下格式的檔名：

```
(填覆結果)雲林縣政府東南方  16.9  公里 (位於雲林縣古坑鄉)，時間 2025-11-21 08:27:03之地震巡察回報
```

- **縣市**：從 `位於XXX縣` 或 `位於XXX市` 提取
- **時間**：從 `時間 YYYY-MM-DD HH:MM:SS` 提取

### 表格內容格式

表格需要包含一個欄位，表頭格式如下：

```
單位(A單位名稱, B單位名稱, C單位名稱)
```

- 括號內列出所有應填寫的單位
- 程式會比對該欄位的實際填寫內容，找出未填寫的單位

## 配置參數

在 `config.py` 中可調整以下參數：

| 參數 | 預設值 | 說明 |
|------|--------|------|
| `MIN_TIME_DIFF_MINUTES` | 10 | 最小時間差（分鐘），不處理太新的表單 |
| `MAX_TIME_DIFF_MINUTES` | 30 | 最大時間差（分鐘），不處理太舊的表單 |
| `CHECK_INTERVAL_SECONDS` | 180 | 檢查間隔（秒），每 3 分鐘檢查一次 |
| `RESTART_INTERVAL_SECONDS` | 1209600 | 重啟間隔（秒），每兩週重啟 |
| `TIMEZONE` | Asia/Taipei | 時區設定 |

## 日誌說明

### 應用程式日誌 (`logs/app.log`)

記錄所有程式運行資訊，包括：
- 啟動/停止訊息
- 每次檢查的結果
- 處理的表單資訊
- 發送的通知

### 錯誤日誌 (`logs/error.log`)

只記錄錯誤訊息，包括：
- API 呼叫失敗
- 表單解析錯誤
- 通知發送失敗

## 故障排除

### Google API 錯誤

1. 確認 `credentials.json` 檔案存在且格式正確
2. 確認已啟用 Google Sheets API 和 Google Drive API
3. 確認服務帳號已被加入 Google Drive 資料夾的共用對象

### Telegram 通知失敗

1. 確認 Bot Token 正確
2. 確認 Bot 已被加入目標群組/頻道
3. 確認 Chat ID 正確（群組 ID 通常以 `-100` 開頭）

### 找不到表單

1. 確認表單檔名格式正確
2. 確認表單建立時間在 10~30 分鐘的時間窗口內
3. 檢查 `GOOGLE_DRIVE_FOLDER_ID` 設定是否正確

## 授權

MIT License
