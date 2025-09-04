import openai
import logging
import random
from typing import Optional
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)

class AIReplyGenerator:
    def __init__(self, api_key: str, model: str = "gpt-4o-mini", system_prompt: str = None):
        self.client = openai.OpenAI(api_key=api_key)
        self.model = model
        self.system_prompt = system_prompt or self._get_default_system_prompt()
        
    def _get_default_system_prompt(self) -> str:
        return """Bạn là người quản lý kênh YouTube thân thiện và nhiệt tình. 
Nhiệm vụ của bạn là trả lời các bình luận của người xem một cách tự nhiên và thu hút.

Hướng dẫn:
- Luôn trả lời bằng tiếng Việt trừ khi người dùng comment bằng tiếng khác
- Giữ câu trả lời ngắn gọn (1-2 câu, tối đa 100 từ)
- Thể hiện sự biết ơn với người xem
- Khuyến khích tương tác thêm (like, subscribe, share)
- Tránh trả lời spam hoặc comment tiêu cực
- Sử dụng emoji phù hợp để tạo không khí thân thiện
- Nếu comment có câu hỏi, hãy trả lời một cách hữu ích

Lưu ý: Chỉ trả lời nội dung chính, không thêm prefix hay suffix."""

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    async def generate_reply(self, comment_text: str, author_name: str = "") -> Optional[str]:
        """Generate a reply to a comment using OpenAI"""
        try:
            # Basic filtering for spam or inappropriate content
            if self._should_skip_comment(comment_text):
                logger.info(f"Skipping inappropriate comment: {comment_text[:50]}...")
                return None
            
            # Prepare the prompt
            user_prompt = f"""Người dùng "{author_name}" đã bình luận: "{comment_text}"

Hãy tạo một câu trả lời thân thiện và phù hợp cho bình luận này."""

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=150,
                temperature=0.8,
                top_p=0.9
            )
            
            reply_text = response.choices[0].message.content.strip()
            
            if not reply_text:
                logger.warning("Empty reply generated")
                return None
            
            # Basic validation
            if len(reply_text) > 500:
                reply_text = reply_text[:500] + "..."
            
            logger.info(f"Generated reply for '{comment_text[:30]}...': '{reply_text[:50]}...'")
            return reply_text
            
        except openai.RateLimitError:
            logger.warning("OpenAI rate limit exceeded, waiting...")
            raise
        except openai.APIError as e:
            logger.error(f"OpenAI API error: {e}")
            raise
        except Exception as e:
            logger.error(f"Failed to generate reply: {e}")
            return None
    
    def _should_skip_comment(self, comment_text: str) -> bool:
        """Basic filtering for comments that shouldn't be replied to"""
        comment_lower = comment_text.lower().strip()
        
        # Skip very short comments
        if len(comment_lower) < 3:
            return True
        
        # Skip obvious spam patterns
        spam_patterns = [
            'first', 'đầu tiên', '1st', 'early', 'sớm',
            'sub4sub', 'subscribe', 'đăng ký kênh',
            'check out my', 'xem kênh của tôi',
            'www.', 'http', '.com', '.net',
            'free money', 'tiền miễn phí', 'click here'
        ]
        
        # Skip if contains spam patterns
        for pattern in spam_patterns:
            if pattern in comment_lower:
                return True
        
        # Skip if mostly special characters or repeated characters
        if len([c for c in comment_text if c.isalnum()]) < len(comment_text) * 0.3:
            return True
        
        # Skip if too many repeated characters
        for char in comment_text:
            if comment_text.count(char) > len(comment_text) * 0.5:
                return True
        
        return False
    
    def update_system_prompt(self, new_prompt: str):
        """Update the system prompt for reply generation"""
        self.system_prompt = new_prompt
        logger.info("System prompt updated")
    
    def update_model(self, new_model: str):
        """Update the OpenAI model used for generation"""
        self.model = new_model
        logger.info(f"Model updated to: {new_model}")

class ReplyVariations:
    """Generate variations of replies to make responses more natural"""
    
    GREETING_VARIATIONS = [
        "Cảm ơn bạn đã xem video! ❤️",
        "Rất vui khi thấy bạn quan tâm! 🙏",
        "Cảm ơn bạn rất nhiều! 😊",
        "Appreciate your support! 💝",
        "Thanks for watching! 🎉"
    ]
    
    ENCOURAGEMENT_VARIATIONS = [
        "Đừng quên like và subscribe nhé! 👍",
        "Hãy chia sẻ nếu bạn thấy hữu ích! 🔄",
        "Subscribe để xem thêm nội dung hay! 📺",
        "Like if you enjoyed this! ❤️",
        "Share với bạn bè nha! 💌"
    ]
    
    @staticmethod
    def add_variation(reply_text: str) -> str:
        """Add natural variations to make replies less repetitive"""
        
        # Random chance to add greeting/encouragement
        if random.random() < 0.3:  # 30% chance
            if random.random() < 0.5:
                greeting = random.choice(ReplyVariations.GREETING_VARIATIONS)
                reply_text = f"{greeting} {reply_text}"
            else:
                encouragement = random.choice(ReplyVariations.ENCOURAGEMENT_VARIATIONS)
                reply_text = f"{reply_text} {encouragement}"
        
        return reply_text