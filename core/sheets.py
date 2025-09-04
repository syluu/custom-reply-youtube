import gspread
import pandas as pd
from google.oauth2.service_account import Credentials as ServiceAccountCredentials
from google.oauth2.credentials import Credentials as OAuthCredentials
from google_auth_oauthlib.flow import Flow
from google.auth.transport.requests import Request
from datetime import datetime
import logging
from typing import List, Dict, Optional
import re
import json
import os
from pathlib import Path

logger = logging.getLogger(__name__)

class GoogleSheetsManager:
    def __init__(self, credentials_path: str = "credentials.json"):
        self.credentials_path = credentials_path
        self.token_path = Path("assets/google_token.json")
        self.gc = None
        self.sheet = None
        self.worksheet = None
        self.scopes = [
            'https://www.googleapis.com/auth/spreadsheets',
            'https://www.googleapis.com/auth/drive'
        ]
        
        # Ensure assets directory exists
        self.token_path.parent.mkdir(exist_ok=True)
        
    def _is_service_account_file(self, config: dict) -> bool:
        """Check if the config is a service account file"""
        return 'client_email' in config and 'private_key' in config and 'token_uri' in config
    
    def _is_oauth_client_file(self, config: dict) -> bool:
        """Check if the config is an OAuth client file"""
        return ('web' in config or 'installed' in config) and 'client_id' in (config.get('web', {}) or config.get('installed', {}))
    
    def _load_oauth_token(self) -> Optional[OAuthCredentials]:
        """Load saved OAuth token"""
        try:
            if not self.token_path.exists():
                return None
                
            with open(self.token_path, 'r', encoding='utf-8') as f:
                token_data = json.load(f)
            
            credentials = OAuthCredentials.from_authorized_user_info(token_data, self.scopes)
            
            # Refresh token if expired
            if credentials.expired and credentials.refresh_token:
                credentials.refresh(Request())
                self._save_oauth_token(credentials)
            
            return credentials
            
        except Exception as e:
            logger.error(f"Failed to load saved OAuth token: {e}")
            return None
    
    def _save_oauth_token(self, credentials: OAuthCredentials):
        """Save OAuth token to file"""
        try:
            token_data = {
                'token': credentials.token,
                'refresh_token': credentials.refresh_token,
                'token_uri': credentials.token_uri,
                'client_id': credentials.client_id,
                'client_secret': credentials.client_secret,
                'scopes': credentials.scopes
            }
            
            with open(self.token_path, 'w', encoding='utf-8') as f:
                json.dump(token_data, f, indent=2)
            
            logger.info("OAuth token saved")
            
        except Exception as e:
            logger.error(f"Failed to save OAuth token: {e}")
        
    def authenticate(self) -> bool:
        """Authenticate with Google Sheets API"""
        try:
            if not os.path.exists(self.credentials_path):
                logger.error(f"Credentials file not found: {self.credentials_path}")
                return False
            
            # Load credentials config
            with open(self.credentials_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            
            creds = None
            
            # Check if it's a service account file
            if self._is_service_account_file(config):
                logger.info("Using service account authentication")
                creds = ServiceAccountCredentials.from_service_account_file(
                    self.credentials_path, scopes=self.scopes
                )
            
            # Check if it's an OAuth client file
            elif self._is_oauth_client_file(config):
                logger.info("Using OAuth client authentication")
                
                # Try to load existing token first
                creds = self._load_oauth_token()
                
                if not creds or not creds.valid:
                    logger.warning("No valid OAuth token found. Manual authentication required.")
                    logger.info("Use the web interface to complete OAuth authentication")
                    return False
            
            else:
                logger.error("Invalid credentials file format. Expected service account or OAuth client file.")
                return False
            
            if creds:
                self.gc = gspread.authorize(creds)
                logger.info("Successfully authenticated with Google Sheets")
                return True
            else:
                return False
            
        except Exception as e:
            logger.error(f"Failed to authenticate with Google Sheets: {e}")
            return False
    
    def authenticate_with_oauth_token(self, token_data: dict) -> bool:
        """Authenticate using existing OAuth token data"""
        try:
            # Save the token data
            with open(self.token_path, 'w', encoding='utf-8') as f:
                json.dump(token_data, f, indent=2)
            
            # Load and use the credentials
            creds = self._load_oauth_token()
            if creds and creds.valid:
                self.gc = gspread.authorize(creds)
                logger.info("Successfully authenticated with Google Sheets using OAuth token")
                return True
            else:
                logger.error("Failed to validate OAuth credentials")
                return False
                
        except Exception as e:
            logger.error(f"Failed to authenticate with OAuth token: {e}")
            return False
    
    def connect_sheet(self, sheet_url: str) -> bool:
        """Connect to a specific Google Sheet"""
        try:
            if not self.gc:
                if not self.authenticate():
                    return False
            
            # Extract sheet ID from URL
            sheet_id = self._extract_sheet_id(sheet_url)
            if not sheet_id:
                logger.error("Invalid sheet URL format")
                return False
            
            self.sheet = self.gc.open_by_key(sheet_id)
            self.worksheet = self.sheet.get_worksheet(0)  # First worksheet
            logger.info(f"Connected to sheet: {self.sheet.title}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to sheet: {e}")
            return False
    
    def _extract_sheet_id(self, sheet_url: str) -> Optional[str]:
        """Extract sheet ID from Google Sheets URL"""
        patterns = [
            r'/spreadsheets/d/([a-zA-Z0-9-_]+)',
            r'/spreadsheets/u/\d+/d/([a-zA-Z0-9-_]+)',
            r'docs\.google\.com/spreadsheets/d/([a-zA-Z0-9-_]+)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, sheet_url)
            if match:
                return match.group(1)
        
        return None
    
    def get_video_urls(self) -> List[str]:
        """Get list of video URLs from the sheet"""
        try:
            if not self.worksheet:
                logger.error("Worksheet not connected")
                return []
            
            # Get all records
            records = self.worksheet.get_all_records()
            
            video_urls = []
            for record in records:
                video_url = record.get('video_url', '').strip()
                if video_url and self._is_valid_youtube_url(video_url):
                    video_urls.append(video_url)
            
            logger.info(f"Found {len(video_urls)} valid video URLs")
            return video_urls
            
        except Exception as e:
            logger.error(f"Failed to get video URLs: {e}")
            return []
    
    def _is_valid_youtube_url(self, url: str) -> bool:
        """Validate YouTube URL format"""
        youtube_patterns = [
            r'https?://(?:www\.)?youtube\.com/watch\?v=[\w-]+',
            r'https?://(?:www\.)?youtu\.be/[\w-]+',
            r'https?://(?:www\.)?youtube\.com/embed/[\w-]+'
        ]
        
        for pattern in youtube_patterns:
            if re.match(pattern, url):
                return True
        
        return False
    
    def update_video_status(self, video_url: str, stats: Dict) -> bool:
        """Update video processing status and statistics"""
        try:
            if not self.worksheet:
                logger.error("Worksheet not connected")
                return False
            
            # Find the row with matching video URL
            records = self.worksheet.get_all_records()
            row_index = None
            
            for i, record in enumerate(records):
                if record.get('video_url', '').strip() == video_url:
                    row_index = i + 2  # +2 because sheets are 1-indexed and header is row 1
                    break
            
            if row_index is None:
                logger.warning(f"Video URL not found in sheet: {video_url}")
                return False
            
            # Prepare update data
            current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            report = f"Comments: {stats['total_comments']}, Replied: {stats['replied_count']}, Skipped: {stats['skipped_count']}, Errors: {stats['error_count']}"
            
            # Update the row
            self.worksheet.update(f'B{row_index}:C{row_index}', [[current_time, report]])
            
            logger.info(f"Updated sheet for video: {video_url[:50]}...")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update video status: {e}")
            return False
    
    def get_sheet_data(self) -> pd.DataFrame:
        """Get all sheet data as DataFrame"""
        try:
            if not self.worksheet:
                logger.error("Worksheet not connected")
                return pd.DataFrame()
            
            records = self.worksheet.get_all_records()
            df = pd.DataFrame(records)
            
            if df.empty:
                logger.warning("Sheet is empty")
                return df
            
            # Clean and validate data
            df['video_url'] = df['video_url'].astype(str).str.strip()
            df = df[df['video_url'].str.len() > 0]
            
            return df
            
        except Exception as e:
            logger.error(f"Failed to get sheet data: {e}")
            return pd.DataFrame()
    
    def add_video_url(self, video_url: str) -> bool:
        """Add a new video URL to the sheet"""
        try:
            if not self.worksheet:
                logger.error("Worksheet not connected")
                return False
            
            if not self._is_valid_youtube_url(video_url):
                logger.error(f"Invalid YouTube URL: {video_url}")
                return False
            
            # Check if URL already exists
            existing_urls = self.get_video_urls()
            if video_url in existing_urls:
                logger.info(f"URL already exists: {video_url}")
                return True
            
            # Add new row
            self.worksheet.append_row([video_url, "", ""])
            logger.info(f"Added new video URL: {video_url}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to add video URL: {e}")
            return False
    
    def initialize_sheet_structure(self) -> bool:
        """Initialize sheet with proper headers if empty"""
        try:
            if not self.worksheet:
                logger.error("Worksheet not connected")
                return False
            
            # Check if sheet has headers
            try:
                first_row = self.worksheet.row_values(1)
                if len(first_row) >= 3 and 'video_url' in first_row[0].lower():
                    logger.info("Sheet already has proper structure")
                    return True
            except:
                pass
            
            # Clear sheet and add headers
            self.worksheet.clear()
            headers = ['video_url', 'updated_time', 'report']
            self.worksheet.append_row(headers)
            
            logger.info("Initialized sheet with proper structure")
            return True
            
        except Exception as e:
            logger.error(f"Failed to initialize sheet structure: {e}")
            return False
    
    def get_processing_summary(self) -> Dict:
        """Get summary of processing statistics"""
        try:
            df = self.get_sheet_data()
            
            if df.empty:
                return {
                    'total_videos': 0,
                    'processed_videos': 0,
                    'pending_videos': 0,
                    'last_updated': None
                }
            
            total_videos = len(df)
            processed_videos = len(df[df['updated_time'].astype(str).str.len() > 0])
            pending_videos = total_videos - processed_videos
            
            # Get last update time
            last_updated = None
            if 'updated_time' in df.columns:
                valid_times = df['updated_time'][df['updated_time'].astype(str).str.len() > 0]
                if not valid_times.empty:
                    last_updated = valid_times.iloc[-1]
            
            return {
                'total_videos': total_videos,
                'processed_videos': processed_videos,
                'pending_videos': pending_videos,
                'last_updated': last_updated
            }
            
        except Exception as e:
            logger.error(f"Failed to get processing summary: {e}")
            return {}
    
    def backup_sheet_data(self) -> Optional[str]:
        """Create a backup of current sheet data"""
        try:
            df = self.get_sheet_data()
            if df.empty:
                return None
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_filename = f"sheet_backup_{timestamp}.csv"
            
            df.to_csv(backup_filename, index=False, encoding='utf-8')
            logger.info(f"Sheet data backed up to: {backup_filename}")
            return backup_filename
            
        except Exception as e:
            logger.error(f"Failed to backup sheet data: {e}")
            return None