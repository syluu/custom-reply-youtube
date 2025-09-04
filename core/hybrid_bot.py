import asyncio
import random
import time
from typing import List, Dict, Optional
import logging
from pathlib import Path
from core.auth import YouTubeAuthenticatedBot
from core.youtube import YouTubeBot
from core.ai_reply import AIReplyGenerator

logger = logging.getLogger(__name__)

class HybridYouTubeBot:
    """
    Hybrid bot combining OAuth authentication with Playwright automation
    - Uses OAuth for authentication and API access
    - Uses Playwright for complex interactions when needed
    """
    
    def __init__(self):
        self.auth_bot = YouTubeAuthenticatedBot()
        self.playwright_bot: Optional[YouTubeBot] = None
        self.use_api_only = True  # Prefer API over Playwright when possible
        
    def authenticate(self) -> bool:
        """Authenticate using OAuth"""
        return self.auth_bot.authenticate()
    
    def is_authenticated(self) -> bool:
        """Check authentication status"""
        return self.auth_bot.is_authenticated()
    
    def get_user_info(self) -> Optional[Dict]:
        """Get user information"""
        return self.auth_bot.get_user_info()
    
    def get_authorization_url(self) -> Optional[str]:
        """Get OAuth authorization URL"""
        return self.auth_bot.get_authorization_url()
    
    def exchange_code_for_token(self, auth_code: str) -> bool:
        """Exchange authorization code for token"""
        return self.auth_bot.exchange_code_for_token(auth_code)
    
    def logout(self):
        """Logout from all services"""
        self.auth_bot.logout()
        if self.playwright_bot:
            # Close playwright bot if it exists
            try:
                asyncio.run(self.playwright_bot.close())
            except:
                pass
            self.playwright_bot = None
    
    async def init_playwright_bot(self, headless: bool = True) -> bool:
        """Initialize Playwright bot for advanced interactions"""
        try:
            if not self.playwright_bot:
                self.playwright_bot = YouTubeBot(headless=headless)
                await self.playwright_bot.start()
            return True
        except Exception as e:
            logger.error(f"Failed to initialize Playwright bot: {e}")
            return False
    
    def get_video_comments(self, video_url: str, max_results: int = 100, use_api: bool = True) -> List[Dict]:
        """
        Get video comments using API (preferred) or Playwright fallback
        """
        try:
            if use_api and self.use_api_only:
                # Extract video ID from URL
                video_id = self.auth_bot.extract_video_id(video_url)
                if video_id:
                    comments = self.auth_bot.get_video_comments_api(video_id, max_results)
                    if comments:
                        logger.info(f"Retrieved {len(comments)} comments via YouTube API")
                        return self._format_api_comments(comments)
                    else:
                        logger.warning("No comments retrieved via API, may need Playwright fallback")
                        return []
            
            # Fallback to Playwright (not implemented in this async context)
            logger.info("API method used for comment retrieval")
            return []
            
        except Exception as e:
            logger.error(f"Failed to get comments: {e}")
            return []
    
    def _format_api_comments(self, api_comments: List[Dict]) -> List[Dict]:
        """Format API comments to match Playwright format"""
        formatted_comments = []
        
        for comment in api_comments:
            formatted_comments.append({
                'text': comment['text'],
                'author': comment['author'],
                'comment_id': comment['id'],
                'author_channel_id': comment.get('author_channel_id'),
                'like_count': comment.get('like_count', 0),
                'replied_by_channel': comment.get('replied_by_channel', False),
                'api_comment': True  # Flag to indicate this is from API
            })
        
        return formatted_comments
    
    def reply_to_comment(self, comment: Dict, reply_text: str, dry_run: bool = False) -> bool:
        """
        Reply to comment using API (preferred) or Playwright fallback
        """
        try:
            if dry_run:
                logger.info(f"[DRY RUN] Would reply to '{comment['text'][:50]}...' with: '{reply_text}'")
                return True
            
            # Use API if available
            if comment.get('api_comment') and 'comment_id' in comment:
                success = self.auth_bot.reply_to_comment_api(
                    comment['comment_id'], 
                    reply_text, 
                    dry_run
                )
                if success:
                    logger.info(f"Successfully replied via API to comment by {comment['author']}")
                    return True
            
            # Fallback to Playwright would go here
            logger.warning("Playwright fallback not available in this context")
            return False
            
        except Exception as e:
            logger.error(f"Failed to reply to comment: {e}")
            return False
    
    async def process_video_comments(
        self,
        video_url: str,
        reply_generator: AIReplyGenerator,
        max_replies: int = 5,
        max_comments: int = 100,
        only_unreplied: bool = True,
        dry_run: bool = False
    ) -> Dict:
        """Process video comments and reply appropriately"""
        
        stats = {
            'total_comments': 0,
            'replied_count': 0,
            'skipped_count': 0,
            'error_count': 0
        }
        
        try:
            logger.info(f"Processing video: {video_url}")
            logger.info(f"Configuration: max_replies={max_replies}, max_comments={max_comments}, only_unreplied={only_unreplied}, dry_run={dry_run}")
            
            # Get comments using API
            comments = self.get_video_comments(video_url, max_comments, use_api=True)
            stats['total_comments'] = len(comments)
            
            if not comments:
                logger.warning("No comments found for video")
                return stats
            
            logger.info(f"Found {len(comments)} comments to analyze")
            
            replied_count = 0
            
            for comment in comments:
                if replied_count >= max_replies:
                    logger.info(f"Reached max replies limit ({max_replies})")
                    break
                
                # Skip if only processing unreplied comments and this one has a channel reply
                if only_unreplied and comment.get('replied_by_channel', False):
                    stats['skipped_count'] += 1
                    logger.info(f"Skipping comment by {comment['author']} - already replied by channel")
                    continue
                elif only_unreplied:
                    logger.info(f"Processing comment by {comment['author']} - no channel reply detected")
                
                # Generate reply using AI
                try:
                    reply_text = await reply_generator.generate_reply(
                        comment['text'], 
                        comment['author']
                    )
                    
                    if not reply_text:
                        stats['error_count'] += 1
                        continue
                    
                    # Reply to comment
                    success = self.reply_to_comment(comment, reply_text, dry_run)
                    
                    if success:
                        replied_count += 1
                        stats['replied_count'] += 1
                        
                        # Add delay between replies
                        if not dry_run:
                            delay = random.randint(2000, 5000)  # 2-5 seconds for API
                            logger.info(f"Waiting {delay}ms before next reply...")
                            await asyncio.sleep(delay / 1000)
                    else:
                        stats['error_count'] += 1
                        
                except Exception as e:
                    logger.error(f"Error processing comment: {e}")
                    stats['error_count'] += 1
            
            logger.info(f"Video processing completed - Total: {stats['total_comments']}, Replied: {stats['replied_count']}, Skipped: {stats['skipped_count']}, Errors: {stats['error_count']}")
            
            if only_unreplied and stats['skipped_count'] > 0:
                logger.info(f"'Only Unreplied' filter skipped {stats['skipped_count']} comments that already have channel replies")
            elif only_unreplied:
                logger.info("'Only Unreplied' filter active - no comments were skipped (none had existing channel replies)")
            
            return stats
            
        except Exception as e:
            logger.error(f"Failed to process video comments: {e}")
            stats['error_count'] += 1
            return stats