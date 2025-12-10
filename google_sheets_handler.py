# -*- coding: utf-8 -*-
"""
Google Sheets 處理模組 - 負責讀取和解析 Google Sheets
"""

import re
import logging
from datetime import datetime
from typing import Optional, Dict, List, Set, Tuple

from google.oauth2 import service_account
from googleapiclient.discovery import build
import gspread
import pytz

import config

logger = logging.getLogger(__name__)


class GoogleSheetsHandler:
    """處理 Google Drive 和 Google Sheets 的操作"""
    
    def __init__(self):
        """初始化 Google API 連線"""
        self.credentials = None
        self.drive_service = None
        self.gspread_client = None
        self.timezone = pytz.timezone(config.TIMEZONE)
        self._initialize_services()
    
    def _initialize_services(self):
        """初始化 Google 服務"""
        try:
            # 建立認證
            self.credentials = service_account.Credentials.from_service_account_file(
                config.GOOGLE_SERVICE_ACCOUNT_FILE,
                scopes=config.SCOPES
            )
            
            # 初始化 Google Drive API
            self.drive_service = build('drive', 'v3', credentials=self.credentials)
            
            # 初始化 gspread
            self.gspread_client = gspread.authorize(self.credentials)
            
            logger.info("Google 服務初始化成功")
        except Exception as e:
            logger.error(f"Google 服務初始化失敗: {e}")
            raise
    
    def get_recent_sheets(self) -> List[Dict]:
        """
        取得近 MIN_TIME_DIFF_MINUTES ~ MAX_TIME_DIFF_MINUTES 分鐘內的 Google Sheets
        
        Returns:
            List[Dict]: 符合條件的 Google Sheets 列表，每個項目包含:
                - id: 檔案 ID
                - name: 檔案名稱
                - created_time: 建立時間
                - county: 縣市 (從檔名解析)
                - sheet_time: 表單時間 (從檔名解析)
        """
        try:
            # 搜尋 Google Sheets 檔案
            query = "mimeType='application/vnd.google-apps.spreadsheet'"
            
            # 如果有指定資料夾，加入資料夾過濾條件
            if config.GOOGLE_DRIVE_FOLDER_ID:
                query += f" and '{config.GOOGLE_DRIVE_FOLDER_ID}' in parents"
            
            # 搜尋檔案
            results = self.drive_service.files().list(
                q=query,
                spaces='drive',
                fields='files(id, name, createdTime, modifiedTime)',
                orderBy='createdTime desc',
                pageSize=100  # 取得最近100個檔案
            ).execute()
            
            files = results.get('files', [])
            
            # 過濾符合時間條件的檔案
            now = datetime.now(self.timezone)
            filtered_sheets = []
            
            for file in files:
                # 解析檔名
                parsed = self._parse_filename(file['name'])
                if not parsed:
                    continue
                
                county, sheet_time = parsed
                
                # 計算時間差 (分鐘)
                time_diff = (now - sheet_time).total_seconds() / 60
                
                # 檢查是否在時間窗口內 (10~30 分鐘)
                if config.MIN_TIME_DIFF_MINUTES <= time_diff <= config.MAX_TIME_DIFF_MINUTES:
                    filtered_sheets.append({
                        'id': file['id'],
                        'name': file['name'],
                        'created_time': file.get('createdTime'),
                        'county': county,
                        'sheet_time': sheet_time
                    })
                    logger.debug(f"找到符合條件的表單: {file['name']} (時間差: {time_diff:.1f} 分鐘)")
            
            logger.info(f"共找到 {len(filtered_sheets)} 個符合時間條件的表單")
            return filtered_sheets
            
        except Exception as e:
            logger.error(f"取得 Google Sheets 列表失敗: {e}")
            raise
    
    def _parse_filename(self, filename: str) -> Optional[Tuple[str, datetime]]:
        """
        解析檔名，提取縣市和時間
        
        檔名格式範例: (填覆結果)雲林縣政府東南方  16.9  公里 (位於雲林縣古坑鄉)，時間 2025-11-21 08:27:03之地震巡察回報
        
        Args:
            filename: 檔案名稱
            
        Returns:
            Tuple[str, datetime]: (縣市, 時間) 或 None (解析失敗)
        """
        try:
            # 提取縣市
            county_match = re.search(config.FILENAME_COUNTY_PATTERN, filename)
            if not county_match:
                logger.debug(f"無法從檔名解析縣市: {filename}")
                return None
            county = county_match.group(1)
            
            # 提取時間
            time_match = re.search(config.FILENAME_TIME_PATTERN, filename)
            if not time_match:
                logger.debug(f"無法從檔名解析時間: {filename}")
                return None
            
            time_str = time_match.group(1)
            sheet_time = datetime.strptime(time_str, "%Y-%m-%d %H:%M:%S")
            sheet_time = self.timezone.localize(sheet_time)
            
            return (county, sheet_time)
            
        except Exception as e:
            logger.debug(f"解析檔名失敗: {filename}, 錯誤: {e}")
            return None
    
    def get_unfilled_units(self, sheet_id: str) -> Optional[Set[str]]:
        """
        讀取表單並找出未填寫的單位
        
        Args:
            sheet_id: Google Sheet 的 ID
            
        Returns:
            Set[str]: 未填寫的單位集合，或 None (讀取失敗)
        """
        try:
            # 開啟表單
            spreadsheet = self.gspread_client.open_by_key(sheet_id)
            worksheet = spreadsheet.sheet1  # 取得第一個工作表
            
            # 取得所有資料
            all_values = worksheet.get_all_values()
            
            if not all_values:
                logger.warning(f"表單 {sheet_id} 沒有資料")
                return None
            
            # 找到單位欄位
            header_row = all_values[0]
            unit_column_index = None
            expected_units = set()
            
            for idx, header in enumerate(header_row):
                if config.UNIT_COLUMN_KEYWORD in header:
                    unit_column_index = idx
                    # 解析表頭中的預期單位
                    unit_match = re.search(config.UNIT_HEADER_PATTERN, header)
                    if unit_match:
                        units_str = unit_match.group(1)
                        # 分割單位列表 (可能以逗號、頓號或空格分隔)
                        expected_units = set(
                            u.strip() 
                            for u in re.split(r'[,、\s]+', units_str) 
                            if u.strip()
                        )
                    break
            
            if unit_column_index is None:
                logger.warning(f"表單 {sheet_id} 找不到單位欄位")
                return None
            
            if not expected_units:
                logger.warning(f"表單 {sheet_id} 無法從表頭解析預期單位")
                return None
            
            # 收集已填寫的單位
            filled_units = set()
            for row in all_values[1:]:  # 跳過表頭
                if len(row) > unit_column_index and row[unit_column_index].strip():
                    filled_units.add(row[unit_column_index].strip())
            
            # 計算未填寫的單位
            unfilled_units = expected_units - filled_units
            
            logger.info(f"表單 {sheet_id} - 預期單位: {expected_units}, 已填寫: {filled_units}, 未填寫: {unfilled_units}")
            
            return unfilled_units
            
        except Exception as e:
            logger.error(f"讀取表單 {sheet_id} 失敗: {e}")
            raise
    
    def process_sheets(self, sheets: List[Dict], processed_files: Set[str]) -> Dict[str, Dict]:
        """
        處理多個表單，整合未填寫單位
        
        Args:
            sheets: 表單列表
            processed_files: 已處理過的檔案名稱集合
            
        Returns:
            Dict[str, Dict]: 按縣市整合的結果
                {
                    "雲林縣": {
                        "unfilled_units": {"單位A", "單位B"},
                        "sheet_times": ["2025-11-21 08:27:03"]
                    }
                }
        """
        results = {}
        newly_processed = []
        
        for sheet in sheets:
            # 跳過已處理的檔案
            if sheet['name'] in processed_files:
                logger.debug(f"跳過已處理的檔案: {sheet['name']}")
                continue
            
            try:
                # 取得未填寫的單位
                unfilled = self.get_unfilled_units(sheet['id'])
                
                if unfilled is None:
                    logger.warning(f"無法處理表單: {sheet['name']}")
                    newly_processed.append(sheet['name'])  # 仍標記為已處理，避免重複嘗試
                    continue
                
                # 如果有未填寫的單位，加入結果
                if unfilled:
                    county = sheet['county']
                    sheet_time_str = sheet['sheet_time'].strftime("%Y-%m-%d %H:%M:%S")
                    
                    if county not in results:
                        results[county] = {
                            'unfilled_units': set(),
                            'sheet_times': []
                        }
                    
                    results[county]['unfilled_units'].update(unfilled)
                    results[county]['sheet_times'].append(sheet_time_str)
                
                newly_processed.append(sheet['name'])
                logger.info(f"成功處理表單: {sheet['name']}")
                
            except Exception as e:
                logger.error(f"處理表單 {sheet['name']} 時發生錯誤: {e}")
                # 不將失敗的檔案標記為已處理，下次會重試
        
        return results, newly_processed
