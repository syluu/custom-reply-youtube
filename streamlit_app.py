import streamlit as st
import asyncio
import logging
import os
import sys
from datetime import datetime
import json
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Fix Windows asyncio policy for Python 3.8+ 
if sys.platform.startswith('win'):
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

# Import our modules
from core.youtube import YouTubeBot
from core.ai_reply import AIReplyGenerator
from core.sheets import GoogleSheetsManager
from core.auth import YouTubeAuthenticatedBot
from core.hybrid_bot import HybridYouTubeBot

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Page config
st.set_page_config(
    page_title="YouTube Auto Reply Tool",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
if 'processing' not in st.session_state:
    st.session_state.processing = False
if 'youtube_bot' not in st.session_state:
    st.session_state.youtube_bot = None
if 'youtube_auth_bot' not in st.session_state:
    st.session_state.youtube_auth_bot = HybridYouTubeBot()
if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False
if 'user_info' not in st.session_state:
    st.session_state.user_info = None
if 'stats' not in st.session_state:
    st.session_state.stats = {
        'videos_processed': 0,
        'total_replies': 0,
        'total_comments': 0,
        'errors': 0
    }

def main():
    st.title("🤖 YouTube Auto Reply Tool")
    st.markdown("Tự động trả lời bình luận YouTube với AI thông minh")
    
    # Sidebar configuration
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        # Load configuration from .env
        openai_api_key = os.getenv("OPENAI_API_KEY")
        sheet_url = os.getenv("GOOGLE_SHEET_URL")
        credentials_path = os.getenv("GOOGLE_SHEETS_CREDENTIALS_PATH", "sheets_service_account.json")
        
        # Display configuration status
        st.subheader("📋 Environment Configuration")
        
        # OpenAI API Key status
        if openai_api_key:
            st.success("✅ OpenAI API Key: Configured")
        else:
            st.error("❌ OpenAI API Key: Not configured")
            st.info("Add OPENAI_API_KEY to your .env file")
        
        # Google Sheet URL status
        if sheet_url:
            st.success("✅ Google Sheet URL: Configured")
            st.info(f"Sheet: {sheet_url[:50]}...")
        else:
            st.error("❌ Google Sheet URL: Not configured")
            st.info("Add GOOGLE_SHEET_URL to your .env file")
        
        # Credentials file status
        if os.path.exists(credentials_path):
            st.success("✅ Google Credentials: Found")
            st.info(f"File: {credentials_path}")
        else:
            st.error("❌ Google Credentials: Not found")
            st.info(f"Place {credentials_path} in project root")
        
        st.markdown("---")
        
        # LLM Model Selection
        st.subheader("🧠 LLM Model")
        model_options = [
            "gpt-4o-mini",
            "gpt-4o", 
            "gpt-3.5-turbo",
            "gpt-4-turbo"
        ]
        selected_model = st.selectbox("Model", model_options, index=0)
        
        # System Prompt
        st.subheader("💬 System Prompt")
        default_prompt = """Bạn là người quản lý kênh YouTube thân thiện và nhiệt tình. 
Luôn trả lời một cách tích cực, khuyến khích tương tác, 
và cảm ơn người xem đã quan tâm đến nội dung."""
        
        system_prompt = st.text_area(
            "System Prompt",
            value=default_prompt,
            height=100,
            help="Hướng dẫn cho AI về phong cách trả lời"
        )
        
        # Processing Options
        st.subheader("🎯 Processing Options")
        
        headless_mode = st.checkbox(
            "Headless Mode",
            value=True,
            help="Chạy browser ẩn (chỉ bật sau khi đã login)"
        )
        
        dry_run = st.checkbox(
            "Dry Run",
            value=False,
            help="Chế độ thử nghiệm (không gửi reply thật)"
        )
        
        only_unreplied = st.checkbox(
            "Only Unreplied",
            value=True,
            help="Chỉ trả lời comment chưa được kênh phản hồi"
        )
        
        # Limits & Delays
        st.subheader("⏰ Limits & Delays")
        
        max_replies_per_video = st.number_input(
            "Max Replies per Video",
            min_value=1,
            max_value=50,
            value=5,
            help="Giới hạn số reply mỗi video"
        )
        
        max_replies_per_run = st.number_input(
            "Max Replies per Run",
            min_value=1,
            max_value=500,
            value=50,
            help="Giới hạn tổng số reply mỗi lần chạy"
        )
        
        max_scroll_depth = st.number_input(
            "Max Scroll Depth",
            min_value=1,
            max_value=20,
            value=5,
            help="Số lần cuộn để load comment"
        )
        
        col1, col2 = st.columns(2)
        with col1:
            reply_delay_min = st.number_input(
                "Min Delay (ms)",
                min_value=500,
                max_value=5000,
                value=800,
                help="Delay tối thiểu giữa các reply"
            )
        with col2:
            reply_delay_max = st.number_input(
                "Max Delay (ms)",
                min_value=1000,
                max_value=10000,
                value=2500,
                help="Delay tối đa giữa các reply"
            )
    
    # Main content
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.subheader("🚀 Control Panel")
        
        # Check if already authenticated
        auth_bot = st.session_state.youtube_auth_bot
        
        # Try auto-authentication first
        if not st.session_state.logged_in and auth_bot.authenticate():
            st.session_state.logged_in = True
            st.session_state.user_info = auth_bot.get_user_info()
        
        # Login section
        if not st.session_state.logged_in:
            st.subheader("🔐 Google OAuth Login")
            
            # Step 1: Get authorization URL
            if 'auth_url' not in st.session_state:
                if st.button("🔐 Login with Google", use_container_width=True):
                    with st.spinner("Preparing OAuth login..."):
                        auth_url = auth_bot.get_authorization_url()
                        if auth_url:
                            st.session_state.auth_url = auth_url
                            st.rerun()
                        else:
                            st.error("❌ Failed to create authorization URL. Check credentials.json")
            
            # Step 2: Show authorization URL and automatic login
            if 'auth_url' in st.session_state:
                st.success("🔗 Authorization URL generated!")
                st.markdown(f"**[Click here to authorize]({st.session_state.auth_url})**")
                st.info("🚀 After clicking the link and authorizing, the app will automatically complete the login process!")
                
                col_auto, col_manual, col_cancel = st.columns([2, 2, 1])
                
                with col_auto:
                    if st.button("🔄 Wait for Auto Login", use_container_width=True):
                        with st.spinner("Waiting for authorization... Please complete the OAuth flow in your browser."):
                            if auth_bot.exchange_code_for_token():  # No code needed - will wait automatically
                                st.session_state.logged_in = True
                                st.session_state.user_info = auth_bot.get_user_info()
                                del st.session_state.auth_url
                                st.success("✅ Successfully authenticated!")
                                
                                # Show token information if available
                                if 'oauth_token_info' in st.session_state:
                                    st.session_state.show_token_info = True
                                
                                st.rerun()
                            else:
                                st.error("❌ Failed to authenticate automatically. Try manual mode or check the logs.")
                
                with col_manual:
                    # Keep manual option as fallback
                    if st.button("📝 Manual Code Entry", use_container_width=True):
                        st.session_state.show_manual_code = True
                        st.rerun()
                
                with col_cancel:
                    if st.button("❌ Cancel"):
                        # Clean up OAuth server when cancelling
                        if 'oauth_auth_instance' in st.session_state:
                            st.session_state.oauth_auth_instance._stop_oauth_server()
                        del st.session_state.auth_url
                        if 'show_manual_code' in st.session_state:
                            del st.session_state.show_manual_code
                        st.rerun()
                
                # Show manual code entry if requested
                if st.session_state.get('show_manual_code', False):
                    st.markdown("---")
                    st.subheader("📝 Manual Code Entry")
                    st.info("If auto-login doesn't work, copy the authorization code from the browser and paste below:")
                    
                    auth_code = st.text_input(
                        "Authorization Code",
                        placeholder="Paste the authorization code here...",
                        help="Copy the code from the browser after authorization"
                    )
                    
                    if st.button("✅ Submit Code", disabled=not auth_code):
                        with st.spinner("Exchanging code for token..."):
                            if auth_bot.exchange_code_for_token(auth_code):
                                st.session_state.logged_in = True
                                st.session_state.user_info = auth_bot.get_user_info()
                                del st.session_state.auth_url
                                del st.session_state.show_manual_code
                                
                                # Show token information if available
                                if 'oauth_token_info' in st.session_state:
                                    st.session_state.show_token_info = True
                                
                                st.success("✅ Successfully authenticated!")
                                st.rerun()
                            else:
                                st.error("❌ Failed to authenticate. Check the code and try again.")
        
        else:
            # Show logged in user info
            st.success("✅ Logged in to Google/YouTube")
            
            if st.session_state.user_info:
                user_info = st.session_state.user_info
                
                col_avatar, col_info = st.columns([1, 3])
                with col_avatar:
                    st.image(user_info.get('thumbnail', ''), width=60)
                with col_info:
                    st.write(f"**{user_info.get('title', 'Unknown')}**")
                    st.write(f"📺 {user_info.get('video_count', '0')} videos")
                    st.write(f"👥 {user_info.get('subscriber_count', '0')} subscribers")
            
            # Show token information if available and requested
            if st.session_state.get('show_token_info', False) and 'oauth_token_info' in st.session_state:
                st.markdown("---")
                st.subheader("🔑 OAuth Token Information")
                
                token_info = st.session_state.oauth_token_info
                
                col_token_left, col_token_right = st.columns([3, 1])
                with col_token_left:
                    # Access Token
                    st.text("Access Token:")
                    access_token_container = st.container()
                    with access_token_container:
                        st.code(token_info['access_token'], language=None)
                    
                    # Other token info
                    st.text(f"Token Type: {token_info['token_type']}")
                    st.text(f"Expires At: {token_info['expires_at']}")
                    st.text(f"Scopes: {', '.join(token_info['scopes'])}")
                    
                    if token_info['refresh_token']:
                        st.text("Refresh Token:")
                        st.code(token_info['refresh_token'], language=None)
                
                with col_token_right:
                    if st.button("📋 Copy Access Token"):
                        # JavaScript to copy to clipboard (note: this won't work in streamlit directly)
                        st.write("Token copied to display above ⬆️")
                    
                    if st.button("❌ Hide Token Info"):
                        st.session_state.show_token_info = False
                        st.rerun()
            
            elif st.session_state.logged_in:
                if st.button("🔑 Show Token Info", use_container_width=True):
                    st.session_state.show_token_info = True
                    st.rerun()
            
            if st.button("🔓 Logout", use_container_width=True):
                auth_bot.logout()
                st.session_state.logged_in = False
                st.session_state.user_info = None
                if 'auth_url' in st.session_state:
                    del st.session_state.auth_url
                if 'oauth_token_info' in st.session_state:
                    del st.session_state.oauth_token_info
                if 'show_token_info' in st.session_state:
                    del st.session_state.show_token_info
                st.rerun()
        
        # Processing controls
        st.markdown("---")
        
        # Validation checks
        can_start = (
            st.session_state.logged_in and
            openai_api_key and
            sheet_url and
            os.path.exists(credentials_path)
        )
        
        if not can_start:
            missing_items = []
            if not st.session_state.logged_in:
                missing_items.append("YouTube login")
            if not openai_api_key:
                missing_items.append("OpenAI API key (.env)")
            if not sheet_url:
                missing_items.append("Google Sheet URL (.env)")
            if not os.path.exists(credentials_path):
                missing_items.append(f"{credentials_path} file")
            
            st.warning(f"⚠️ Missing requirements: {', '.join(missing_items)}")
        
        # Start/Stop buttons
        col_start, col_stop = st.columns(2)
        
        with col_start:
            start_disabled = not can_start or st.session_state.processing
            if st.button(
                "▶️ Start Processing",
                disabled=start_disabled,
                use_container_width=True
            ):
                start_processing(
                    openai_api_key=openai_api_key,
                    model=selected_model,
                    system_prompt=system_prompt,
                    sheet_url=sheet_url,
                    headless_mode=headless_mode,
                    dry_run=dry_run,
                    only_unreplied=only_unreplied,
                    max_replies_per_video=max_replies_per_video,
                    max_replies_per_run=max_replies_per_run,
                    max_scroll_depth=max_scroll_depth
                )
        
        with col_stop:
            if st.button(
                "⏹️ Stop Processing",
                disabled=not st.session_state.processing,
                use_container_width=True
            ):
                st.session_state.processing = False
                st.info("🛑 Processing stopped by user")
    
    with col2:
        st.subheader("📊 Statistics")
        
        # Display current statistics
        stats = st.session_state.stats
        
        metric_col1, metric_col2 = st.columns(2)
        with metric_col1:
            st.metric("Videos Processed", stats['videos_processed'])
            st.metric("Total Comments", stats['total_comments'])
        with metric_col2:
            st.metric("Total Replies", stats['total_replies'])
            st.metric("Errors", stats['errors'])
        
        # Processing status
        if st.session_state.processing:
            st.info("🔄 Processing in progress...")
        else:
            st.success("✅ Ready to process")
    
    # Logs section
    st.markdown("---")
    st.subheader("📋 Processing Logs")
    
    # Create logs container
    if 'log_container' not in st.session_state:
        st.session_state.log_container = st.empty()
    
    # Show logs
    if 'logs' in st.session_state:
        with st.session_state.log_container.container():
            for log_entry in st.session_state.logs[-20:]:  # Show last 20 logs
                timestamp = log_entry.get('timestamp', datetime.now().strftime('%H:%M:%S'))
                level = log_entry.get('level', 'INFO')
                message = log_entry.get('message', '')
                
                if level == 'ERROR':
                    st.error(f"[{timestamp}] {message}")
                elif level == 'WARNING':
                    st.warning(f"[{timestamp}] {message}")
                else:
                    st.info(f"[{timestamp}] {message}")


def add_log(message, level='INFO'):
    """Add log entry to session state"""
    if 'logs' not in st.session_state:
        st.session_state.logs = []
    
    st.session_state.logs.append({
        'timestamp': datetime.now().strftime('%H:%M:%S'),
        'level': level,
        'message': message
    })
    
    # Keep only last 100 logs
    if len(st.session_state.logs) > 100:
        st.session_state.logs = st.session_state.logs[-100:]

def start_processing(**config):
    """Start the processing with given configuration"""
    st.session_state.processing = True
    
    try:
        # Initialize components
        add_log("Initializing components...")
        
        # Setup AI Reply Generator
        ai_generator = AIReplyGenerator(
            api_key=config['openai_api_key'],
            model=config['model'],
            system_prompt=config['system_prompt']
        )
        add_log(f"AI Generator initialized with model: {config['model']}")
        
        # Setup Google Sheets
        credentials_path = os.getenv("GOOGLE_SHEETS_CREDENTIALS_PATH", "credentials.json")
        sheets_manager = GoogleSheetsManager(credentials_path)
        
        # Try OAuth token authentication if available
        if st.session_state.get('logged_in', False) and 'oauth_token_info' in st.session_state:
            token_info = st.session_state.oauth_token_info
            if not sheets_manager.authenticate_with_oauth_token(token_info):
                add_log("Failed to authenticate with Google Sheets using OAuth token", 'ERROR')
                st.session_state.processing = False
                return
        else:
            # Fallback to credentials file authentication
            if not sheets_manager.authenticate():
                add_log("Failed to authenticate with Google Sheets. Please ensure you're logged in with Google OAuth.", 'ERROR')
                st.session_state.processing = False
                return
        
        if not sheets_manager.connect_sheet(config['sheet_url']):
            add_log("Failed to connect to Google Sheet", 'ERROR')
            st.session_state.processing = False
            return
        
        add_log("Google Sheets connected successfully")
        
        # Get video URLs
        video_urls = sheets_manager.get_video_urls()
        if not video_urls:
            add_log("No valid video URLs found in sheet", 'WARNING')
            st.session_state.processing = False
            return
        
        add_log(f"Found {len(video_urls)} videos to process")
        
        # Use hybrid bot for processing
        bot = st.session_state.youtube_auth_bot
        if not bot.is_authenticated():
            add_log("Not authenticated with Google", 'ERROR')
            st.session_state.processing = False
            return
        
        # Initialize Playwright bot if needed with headless mode setting
        if not config.get('dry_run', True):  # Only initialize if not in dry run mode
            add_log(f"Initializing browser (headless: {config.get('headless_mode', True)})...")
            success = asyncio.run(bot.init_playwright_bot(headless=config.get('headless_mode', True)))
            if not success:
                add_log("Failed to initialize browser", 'WARNING')
                add_log("Continuing with API-only mode...")
        else:
            add_log("Running in dry-run mode, skipping browser initialization")
        
        # Process videos
        total_replies = 0
        max_replies_per_run = config['max_replies_per_run']
        
        for i, video_url in enumerate(video_urls):
            if not st.session_state.processing:
                add_log("Processing stopped by user")
                break
            
            if total_replies >= max_replies_per_run:
                add_log(f"Reached maximum replies per run ({max_replies_per_run})")
                break
            
            add_log(f"Processing video {i+1}/{len(video_urls)}: {video_url[:50]}...")
            
            # Process video with proper event loop handling
            async def process_video():
                return await bot.process_video_comments(
                    video_url=video_url,
                    reply_generator=ai_generator,
                    max_replies=config['max_replies_per_video'],
                    max_comments=config['max_scroll_depth'] * 20,  # Estimate comments per scroll
                    only_unreplied=config['only_unreplied'],
                    dry_run=config['dry_run']
                )
            
            try:
                # Handle event loop properly
                try:
                    loop = asyncio.get_event_loop()
                    if loop.is_running():
                        import concurrent.futures
                        with concurrent.futures.ThreadPoolExecutor() as executor:
                            future = executor.submit(asyncio.run, process_video())
                            stats = future.result()
                    else:
                        stats = loop.run_until_complete(process_video())
                except RuntimeError:
                    stats = asyncio.run(process_video())
                
                # Update statistics
                st.session_state.stats['videos_processed'] += 1
                st.session_state.stats['total_comments'] += stats['total_comments']
                st.session_state.stats['total_replies'] += stats['replied_count']
                st.session_state.stats['errors'] += stats['error_count']
                
                total_replies += stats['replied_count']
                
                # Update Google Sheets
                sheets_manager.update_video_status(video_url, stats)
                
                add_log(f"Video processed: {stats['replied_count']} replies, {stats['total_comments']} comments")
                
            except Exception as e:
                add_log(f"Error processing video: {str(e)}", 'ERROR')
                st.session_state.stats['errors'] += 1
        
        add_log(f"Processing completed! Total replies: {total_replies}")
        
    except Exception as e:
        add_log(f"Processing error: {str(e)}", 'ERROR')
    
    finally:
        st.session_state.processing = False

if __name__ == "__main__":
    main()