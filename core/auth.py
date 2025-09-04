import os
import json
import logging
from pathlib import Path
from typing import Optional, Dict, Any
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
import streamlit as st
import threading
import socket
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

logger = logging.getLogger(__name__)

class OAuthCallbackHandler(BaseHTTPRequestHandler):
    """HTTP handler for OAuth callback"""
    
    def do_GET(self):
        """Handle GET request from OAuth redirect"""
        try:
            # Parse the URL and extract parameters
            parsed_url = urlparse(self.path)
            params = parse_qs(parsed_url.query)
            
            # Check if we got an authorization code
            if 'code' in params:
                # Store the authorization code in the server instance
                auth_code = params['code'][0]
                self.server.auth_code = auth_code
                
                # Send success response
                self.send_response(200)
                self.send_header('Content-type', 'text/html')
                self.end_headers()
                
                success_page = f"""
                <html>
                <head>
                    <title>Authorization Successful</title>
                    <style>
                        body {{ font-family: Arial, sans-serif; margin: 40px; }}
                        .container {{ max-width: 600px; margin: 0 auto; }}
                        .token-box {{ 
                            background: #f5f5f5; 
                            border: 1px solid #ddd; 
                            padding: 15px; 
                            margin: 20px 0; 
                            border-radius: 5px;
                            word-break: break-all;
                        }}
                        .copy-btn {{ 
                            background: #007bff; 
                            color: white; 
                            border: none; 
                            padding: 8px 16px; 
                            border-radius: 4px;
                            cursor: pointer;
                            margin-top: 10px;
                        }}
                        .countdown {{ color: #666; margin-top: 20px; }}
                    </style>
                </head>
                <body>
                <div class="container">
                    <h1>✅ Authorization Successful!</h1>
                    <p>OAuth flow completed successfully. You can now return to the application.</p>
                    
                    <h3>Authorization Code:</h3>
                    <div class="token-box" id="authCode">{auth_code}</div>
                    <button class="copy-btn" onclick="copyToClipboard('authCode')">Copy Authorization Code</button>
                    
                    <div class="countdown" id="countdown">This window will close in <span id="timer">5</span> seconds...</div>
                </div>
                
                <script>
                    function copyToClipboard(elementId) {{
                        const element = document.getElementById(elementId);
                        const text = element.textContent;
                        navigator.clipboard.writeText(text).then(function() {{
                            alert('Copied to clipboard!');
                        }});
                    }}
                    
                    let timeLeft = 5;
                    const timer = document.getElementById('timer');
                    
                    const countdown = setInterval(function() {{
                        timeLeft--;
                        timer.textContent = timeLeft;
                        
                        if (timeLeft <= 0) {{
                            clearInterval(countdown);
                            window.close();
                        }}
                    }}, 1000);
                </script>
                </body>
                </html>
                """
                self.wfile.write(success_page.encode())
                
            elif 'error' in params:
                # Handle authorization error
                error = params['error'][0]
                self.server.auth_error = error
                
                self.send_response(400)
                self.send_header('Content-type', 'text/html')
                self.end_headers()
                
                error_page = f"""
                <html>
                <head><title>Authorization Error</title></head>
                <body>
                <h1>❌ Authorization Error</h1>
                <p>Error: {error}</p>
                <p>Please close this window and try again.</p>
                </body>
                </html>
                """
                self.wfile.write(error_page.encode())
            
            else:
                # Unknown request
                self.send_response(400)
                self.send_header('Content-type', 'text/html')
                self.end_headers()
                self.wfile.write(b"Bad request")
                
        except Exception as e:
            logger.error(f"OAuth callback error: {e}")
            self.send_response(500)
            self.end_headers()
    
    def log_message(self, format, *args):
        """Override to suppress HTTP server logs"""
        pass

class GoogleAuth:
    """Google OAuth authentication handler"""
    
    def __init__(self, credentials_path: str = "credentials.json"):
        self.credentials_path = Path(credentials_path)
        self.token_path = Path("assets/google_token.json")
        self.scopes = [
            'https://www.googleapis.com/auth/youtube.force-ssl',
            'https://www.googleapis.com/auth/spreadsheets',
            'https://www.googleapis.com/auth/drive'
        ]
        self.credentials: Optional[Credentials] = None
        self.youtube_service = None
        self.oauth_server = None
        self.server_thread = None
        
        # Ensure assets directory exists
        self.token_path.parent.mkdir(exist_ok=True)
    
    def load_credentials_config(self) -> Optional[Dict[str, Any]]:
        """Load OAuth client configuration from credentials.json"""
        try:
            if not self.credentials_path.exists():
                logger.error(f"Credentials file not found: {self.credentials_path}")
                return None
                
            with open(self.credentials_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            
            # Handle different credential file formats
            if 'web' in config:
                return config['web']
            elif 'installed' in config:
                return config['installed']
            else:
                logger.error("Invalid credentials file format")
                return None
                
        except Exception as e:
            logger.error(f"Failed to load credentials config: {e}")
            return None
    
    def load_saved_token(self) -> Optional[Credentials]:
        """Load saved OAuth token from file"""
        try:
            if not self.token_path.exists():
                return None
                
            with open(self.token_path, 'r', encoding='utf-8') as f:
                token_data = json.load(f)
            
            credentials = Credentials.from_authorized_user_info(token_data, self.scopes)
            
            # Refresh token if expired
            if credentials.expired and credentials.refresh_token:
                credentials.refresh(Request())
                self.save_token(credentials)
            
            logger.info("Loaded saved Google OAuth token")
            return credentials
            
        except Exception as e:
            logger.error(f"Failed to load saved token: {e}")
            return None
    
    def save_token(self, credentials: Credentials):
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
            
            logger.info("Google OAuth token saved")
            
        except Exception as e:
            logger.error(f"Failed to save token: {e}")
    
    def _start_oauth_server(self) -> bool:
        """Start local OAuth callback server"""
        try:
            # Check if port 8081 is available
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                if s.connect_ex(('localhost', 8081)) == 0:
                    logger.warning("Port 8081 is already in use")
                    return False
            
            # Create HTTP server
            self.oauth_server = HTTPServer(('localhost', 8081), OAuthCallbackHandler)
            self.oauth_server.auth_code = None
            self.oauth_server.auth_error = None
            
            # Start server in background thread
            self.server_thread = threading.Thread(
                target=self.oauth_server.serve_forever,
                daemon=True
            )
            self.server_thread.start()
            
            logger.info("OAuth callback server started on http://localhost:8081")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start OAuth server: {e}")
            return False
    
    def _stop_oauth_server(self):
        """Stop local OAuth callback server"""
        try:
            if self.oauth_server:
                self.oauth_server.shutdown()
                self.oauth_server.server_close()
                self.oauth_server = None
            
            if self.server_thread:
                self.server_thread.join(timeout=1)
                self.server_thread = None
                
            logger.info("OAuth callback server stopped")
            
        except Exception as e:
            logger.error(f"Failed to stop OAuth server: {e}")
    
    def get_authorization_url(self) -> Optional[str]:
        """Get Google OAuth authorization URL"""
        try:
            config = self.load_credentials_config()
            if not config:
                return None
            
            # Start OAuth callback server
            if not self._start_oauth_server():
                logger.error("Failed to start OAuth callback server")
                return None
            
            # Create flow
            flow = Flow.from_client_config(
                {'web': config} if 'redirect_uris' in config else {'installed': config},
                scopes=self.scopes
            )
            
            # Use localhost:8081 redirect URI from credentials configuration
            flow.redirect_uri = 'http://localhost:8081'
            
            # Get authorization URL
            auth_url, _ = flow.authorization_url(
                access_type='offline',
                include_granted_scopes='true'
            )
            
            # Store flow in session for later use
            st.session_state.oauth_flow = flow
            st.session_state.oauth_auth_instance = self  # Store reference to this instance
            
            return auth_url
            
        except Exception as e:
            logger.error(f"Failed to get authorization URL: {e}")
            self._stop_oauth_server()
            return None
    
    def wait_for_authorization(self, timeout: int = 120) -> Optional[str]:
        """Wait for authorization code from OAuth server"""
        try:
            if not self.oauth_server:
                logger.error("OAuth server not running")
                return None
            
            import time
            start_time = time.time()
            
            while time.time() - start_time < timeout:
                # Check for authorization code
                if hasattr(self.oauth_server, 'auth_code') and self.oauth_server.auth_code:
                    auth_code = self.oauth_server.auth_code
                    logger.info("Authorization code received from server")
                    self._stop_oauth_server()
                    return auth_code
                
                # Check for authorization error
                if hasattr(self.oauth_server, 'auth_error') and self.oauth_server.auth_error:
                    error = self.oauth_server.auth_error
                    logger.error(f"Authorization error: {error}")
                    self._stop_oauth_server()
                    return None
                
                time.sleep(0.5)  # Check every 500ms
            
            # Timeout reached
            logger.error(f"Authorization timeout after {timeout} seconds")
            self._stop_oauth_server()
            return None
            
        except Exception as e:
            logger.error(f"Error waiting for authorization: {e}")
            self._stop_oauth_server()
            return None
    
    def exchange_code_for_token(self, auth_code: Optional[str] = None) -> bool:
        """Exchange authorization code for access token"""
        try:
            if 'oauth_flow' not in st.session_state:
                logger.error("OAuth flow not found in session")
                return False
            
            flow = st.session_state.oauth_flow
            
            # If no auth_code provided, try to get it from the server
            if not auth_code:
                auth_code = self.wait_for_authorization()
                if not auth_code:
                    return False
            
            # Exchange code for token
            flow.fetch_token(code=auth_code)
            
            # Save credentials
            self.credentials = flow.credentials
            self.save_token(self.credentials)
            
            # Log access token information
            if self.credentials.token:
                logger.info(f"Access Token: {self.credentials.token}")
                logger.info(f"Token Type: {getattr(self.credentials, 'token_type', 'Bearer')}")
                logger.info(f"Expires At: {getattr(self.credentials, 'expiry', 'N/A')}")
                
                # Store token info in session state for display
                try:
                    st.session_state.oauth_token_info = {
                        'access_token': self.credentials.token,
                        'refresh_token': self.credentials.refresh_token,
                        'token_type': getattr(self.credentials, 'token_type', 'Bearer'),
                        'expires_at': str(getattr(self.credentials, 'expiry', 'N/A')),
                        'scopes': self.credentials.scopes
                    }
                except:
                    # Session state not available, skip storing token info
                    pass
            
            # Clean up server if still running
            self._stop_oauth_server()
            
            logger.info("Successfully exchanged authorization code for token")
            return True
            
        except Exception as e:
            logger.error(f"Failed to exchange code for token: {e}")
            self._stop_oauth_server()
            return False
    
    def authenticate(self) -> bool:
        """Main authentication method"""
        try:
            # Try to load saved token first
            self.credentials = self.load_saved_token()
            
            if self.credentials and self.credentials.valid:
                logger.info("Using saved Google OAuth credentials")
                return True
            
            logger.info("No valid saved credentials found")
            return False
            
        except Exception as e:
            logger.error(f"Authentication failed: {e}")
            return False
    
    def get_youtube_service(self):
        """Get authenticated YouTube API service"""
        try:
            if not self.credentials:
                if not self.authenticate():
                    return None
            
            if not self.youtube_service:
                self.youtube_service = build('youtube', 'v3', credentials=self.credentials)
            
            return self.youtube_service
            
        except Exception as e:
            logger.error(f"Failed to create YouTube service: {e}")
            return None
    
    def get_user_info(self) -> Optional[Dict]:
        """Get authenticated user information"""
        try:
            service = self.get_youtube_service()
            if not service:
                return None
            
            # Get channel information
            request = service.channels().list(
                part='snippet,statistics',
                mine=True
            )
            response = request.execute()
            
            if 'items' in response and len(response['items']) > 0:
                channel = response['items'][0]
                return {
                    'channel_id': channel['id'],
                    'title': channel['snippet']['title'],
                    'description': channel['snippet']['description'],
                    'thumbnail': channel['snippet']['thumbnails']['default']['url'],
                    'subscriber_count': channel['statistics'].get('subscriberCount', '0'),
                    'video_count': channel['statistics'].get('videoCount', '0')
                }
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to get user info: {e}")
            return None
    
    def is_authenticated(self) -> bool:
        """Check if user is authenticated"""
        return self.credentials and self.credentials.valid
    
    def logout(self):
        """Logout and clear saved credentials"""
        try:
            if self.token_path.exists():
                self.token_path.unlink()
            
            self.credentials = None
            self.youtube_service = None
            
            # Stop OAuth server if running
            self._stop_oauth_server()
            
            # Clear session state
            if 'oauth_flow' in st.session_state:
                del st.session_state.oauth_flow
            if 'oauth_auth_instance' in st.session_state:
                del st.session_state.oauth_auth_instance
            
            logger.info("Successfully logged out")
            
        except Exception as e:
            logger.error(f"Logout error: {e}")

class YouTubeAuthenticatedBot:
    """YouTube bot with Google OAuth authentication"""
    
    def __init__(self):
        self.auth = GoogleAuth()
        self.youtube_service = None
    
    def authenticate(self) -> bool:
        """Authenticate with Google OAuth"""
        if self.auth.authenticate():
            self.youtube_service = self.auth.get_youtube_service()
            return self.youtube_service is not None
        return False
    
    def get_user_info(self) -> Optional[Dict]:
        """Get authenticated user information"""
        return self.auth.get_user_info()
    
    def is_authenticated(self) -> bool:
        """Check authentication status"""
        return self.auth.is_authenticated()
    
    def get_authorization_url(self) -> Optional[str]:
        """Get OAuth authorization URL"""
        return self.auth.get_authorization_url()
    
    def exchange_code_for_token(self, auth_code: str) -> bool:
        """Exchange authorization code for access token"""
        success = self.auth.exchange_code_for_token(auth_code)
        if success:
            self.youtube_service = self.auth.get_youtube_service()
        return success
    
    def logout(self):
        """Logout"""
        self.auth.logout()
        self.youtube_service = None
    
    def get_video_comments_api(self, video_id: str, max_results: int = 100) -> list:
        """Get video comments using YouTube API"""
        try:
            if not self.youtube_service:
                return []
            
            comments = []
            request = self.youtube_service.commentThreads().list(
                part='snippet,replies',
                videoId=video_id,
                maxResults=min(max_results, 100),
                order='relevance'
            )
            
            while request and len(comments) < max_results:
                response = request.execute()
                
                for item in response['items']:
                    comment_snippet = item['snippet']['topLevelComment']['snippet']
                    
                    # Check if channel owner already replied
                    replied_by_channel = False
                    if 'replies' in item:
                        # Get the authenticated user's channel info to compare
                        user_channel_id = getattr(self, '_user_channel_id', None)
                        if not user_channel_id:
                            try:
                                user_info = self.get_user_info()
                                user_channel_id = user_info.get('channel_id') if user_info else None
                                self._user_channel_id = user_channel_id  # Cache it
                            except:
                                pass
                        
                        for reply in item['replies']['comments']:
                            reply_snippet = reply['snippet']
                            reply_author_id = reply_snippet.get('authorChannelId', {}).get('value')
                            
                            # Check if this reply is from the channel owner (authenticated user)
                            if user_channel_id and reply_author_id == user_channel_id:
                                replied_by_channel = True
                                break
                    
                    comments.append({
                        'id': item['id'],
                        'text': comment_snippet['textDisplay'],
                        'author': comment_snippet['authorDisplayName'],
                        'author_channel_id': comment_snippet.get('authorChannelId', {}).get('value'),
                        'like_count': comment_snippet.get('likeCount', 0),
                        'published_at': comment_snippet['publishedAt'],
                        'replied_by_channel': replied_by_channel
                    })
                
                # Get next page
                if 'nextPageToken' in response and len(comments) < max_results:
                    request = self.youtube_service.commentThreads().list(
                        part='snippet,replies',
                        videoId=video_id,
                        maxResults=min(max_results - len(comments), 100),
                        pageToken=response['nextPageToken'],
                        order='relevance'
                    )
                else:
                    break
            
            logger.info(f"Retrieved {len(comments)} comments via API")
            return comments
            
        except Exception as e:
            logger.error(f"Failed to get comments via API: {e}")
            return []
    
    def reply_to_comment_api(self, comment_id: str, reply_text: str, dry_run: bool = False) -> bool:
        """Reply to comment using YouTube API"""
        try:
            if dry_run:
                logger.info(f"[DRY RUN] Would reply to comment {comment_id}: '{reply_text}'")
                return True
            
            if not self.youtube_service:
                return False
            
            request = self.youtube_service.comments().insert(
                part='snippet',
                body={
                    'snippet': {
                        'parentId': comment_id,
                        'textOriginal': reply_text
                    }
                }
            )
            
            response = request.execute()
            logger.info(f"Successfully replied to comment via API: {comment_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to reply via API: {e}")
            return False
    
    def extract_video_id(self, video_url: str) -> Optional[str]:
        """Extract video ID from YouTube URL"""
        import re
        
        patterns = [
            r'(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/embed\/)([a-zA-Z0-9_-]{11})',
            r'youtube\.com\/watch\?.*v=([a-zA-Z0-9_-]{11})'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, video_url)
            if match:
                return match.group(1)
        
        return None