import asyncio
import random
import time
from typing import List, Dict, Optional
from playwright.async_api import async_playwright, Browser, BrowserContext, Page
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

class YouTubeBot:
    def __init__(self, headless: bool = True, storage_state_path: str = "assets/storage_state.json"):
        self.headless = headless
        self.storage_state_path = Path(storage_state_path)
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        
    async def start(self):
        """Initialize browser and context"""
        playwright = await async_playwright().start()
        self.browser = await playwright.chromium.launch(
            headless=self.headless,
            args=['--no-sandbox', '--disable-setuid-sandbox']
        )
        
        # Load saved session if exists
        storage_state = None
        if self.storage_state_path.exists():
            try:
                with open(self.storage_state_path, 'r', encoding='utf-8') as f:
                    import json
                    storage_state = json.load(f)
                logger.info("Loaded existing session")
            except Exception as e:
                logger.warning(f"Failed to load session: {e}")
        
        self.context = await self.browser.new_context(storage_state=storage_state)
        self.page = await self.context.new_page()
        
        # Set user agent to look more human
        await self.page.set_extra_http_headers({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        })
        
    async def close(self):
        """Close browser and save session"""
        if self.context:
            # Save session state
            storage_state = await self.context.storage_state()
            self.storage_state_path.parent.mkdir(exist_ok=True)
            with open(self.storage_state_path, 'w', encoding='utf-8') as f:
                import json
                json.dump(storage_state, f, indent=2)
            logger.info("Session saved")
            
        if self.browser:
            await self.browser.close()
    
    async def login_youtube(self) -> bool:
        """Navigate to YouTube and check login status"""
        try:
            await self.page.goto('https://www.youtube.com', wait_until='networkidle')
            await self.page.wait_for_timeout(2000)
            
            # Check if already logged in by looking for avatar
            try:
                await self.page.wait_for_selector('img#avatar', timeout=5000)
                logger.info("Already logged in to YouTube")
                return True
            except:
                logger.info("Not logged in, redirecting to login page")
                # Navigate to login page
                await self.page.goto('https://accounts.google.com/signin', wait_until='networkidle')
                return False
                
        except Exception as e:
            logger.error(f"Login check failed: {e}")
            return False
    
    async def get_video_comments(self, video_url: str, max_scroll: int = 5) -> List[Dict]:
        """Fetch comments from a YouTube video"""
        try:
            await self.page.goto(video_url, wait_until='networkidle')
            await self.page.wait_for_timeout(3000)
            
            # Scroll down to load comments
            for i in range(max_scroll):
                await self.page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
                await self.page.wait_for_timeout(random.randint(1000, 2000))
            
            # Wait for comments to load
            await self.page.wait_for_selector('ytd-comment-thread-renderer', timeout=10000)
            
            # Extract comments
            comments = []
            comment_elements = await self.page.query_selector_all('ytd-comment-thread-renderer')
            
            for element in comment_elements:
                try:
                    # Get comment text
                    content_element = await element.query_selector('#content-text, yt-formatted-string#content-text')
                    if not content_element:
                        continue
                        
                    comment_text = await content_element.inner_text()
                    
                    # Get author name
                    author_element = await element.query_selector('#author-text')
                    author_name = await author_element.inner_text() if author_element else "Unknown"
                    
                    # Check if channel has already replied
                    replied_by_channel = False
                    reply_section = await element.query_selector('#replies')
                    if reply_section:
                        channel_replies = await reply_section.query_selector_all('[is-channel-owner]')
                        replied_by_channel = len(channel_replies) > 0
                    
                    # Get reply button
                    reply_button = await element.query_selector('button[aria-label*="Reply"], button[aria-label*="Trả lời"]')
                    
                    comments.append({
                        'text': comment_text.strip(),
                        'author': author_name.strip(),
                        'element': element,
                        'reply_button': reply_button,
                        'replied_by_channel': replied_by_channel
                    })
                    
                except Exception as e:
                    logger.warning(f"Failed to parse comment: {e}")
                    continue
            
            logger.info(f"Found {len(comments)} comments on video")
            return comments
            
        except Exception as e:
            logger.error(f"Failed to get comments: {e}")
            return []
    
    async def reply_to_comment(self, comment: Dict, reply_text: str, dry_run: bool = False) -> bool:
        """Reply to a specific comment"""
        try:
            if dry_run:
                logger.info(f"[DRY RUN] Would reply to '{comment['text'][:50]}...' with: '{reply_text}'")
                return True
            
            if not comment['reply_button']:
                logger.warning("No reply button found for comment")
                return False
            
            # Click reply button
            await comment['reply_button'].click()
            await self.page.wait_for_timeout(random.randint(500, 1000))
            
            # Wait for reply box to appear
            reply_box = await self.page.wait_for_selector(
                'div[contenteditable="true"]#contenteditable-root, div[contenteditable="true"]#textbox',
                timeout=5000
            )
            
            if not reply_box:
                logger.warning("Reply box not found")
                return False
            
            # Type reply
            await reply_box.click()
            await self.page.wait_for_timeout(500)
            await reply_box.fill(reply_text)
            await self.page.wait_for_timeout(random.randint(500, 1000))
            
            # Submit reply
            submit_button = await self.page.query_selector(
                'button[aria-label*="Reply"], button[aria-label*="Trả lời"], '
                'tp-yt-paper-button#submit-button'
            )
            
            if submit_button:
                await submit_button.click()
                await self.page.wait_for_timeout(random.randint(800, 2500))
                logger.info(f"Successfully replied to comment by {comment['author']}")
                return True
            else:
                logger.warning("Submit button not found")
                return False
                
        except Exception as e:
            logger.error(f"Failed to reply to comment: {e}")
            return False
    
    async def process_video_comments(
        self, 
        video_url: str, 
        reply_generator,
        max_replies: int = 5,
        max_scroll: int = 5,
        only_unreplied: bool = True,
        dry_run: bool = False
    ) -> Dict:
        """Process all comments on a video and reply appropriately"""
        
        stats = {
            'total_comments': 0,
            'replied_count': 0,
            'skipped_count': 0,
            'error_count': 0
        }
        
        try:
            logger.info(f"Processing video: {video_url}")
            comments = await self.get_video_comments(video_url, max_scroll)
            stats['total_comments'] = len(comments)
            
            replied_count = 0
            
            for comment in comments:
                if replied_count >= max_replies:
                    logger.info(f"Reached max replies limit ({max_replies})")
                    break
                
                # Skip if only processing unreplied comments and this one has a channel reply
                if only_unreplied and comment['replied_by_channel']:
                    stats['skipped_count'] += 1
                    logger.info(f"Skipping comment by {comment['author']} - already replied by channel")
                    continue
                
                # Generate reply using AI
                try:
                    reply_text = await reply_generator.generate_reply(comment['text'], comment['author'])
                    if not reply_text:
                        stats['error_count'] += 1
                        continue
                        
                    # Reply to comment
                    success = await self.reply_to_comment(comment, reply_text, dry_run)
                    
                    if success:
                        replied_count += 1
                        stats['replied_count'] += 1
                        
                        # Random delay between replies
                        delay = random.randint(800, 2500)
                        logger.info(f"Waiting {delay}ms before next reply...")
                        await self.page.wait_for_timeout(delay)
                    else:
                        stats['error_count'] += 1
                        
                except Exception as e:
                    logger.error(f"Error processing comment: {e}")
                    stats['error_count'] += 1
            
            logger.info(f"Video processing completed. Replied to {replied_count} comments")
            return stats
            
        except Exception as e:
            logger.error(f"Failed to process video comments: {e}")
            stats['error_count'] += 1
            return stats