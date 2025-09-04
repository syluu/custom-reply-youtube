# YouTube Auto-Reply Tool

Công cụ tự động trả lời bình luận YouTube sử dụng AI để tạo phản hồi thông minh và tự nhiên.

## 🌟 Tính năng

- **Đăng nhập tự động**: Đăng nhập YouTube/Google với session lưu trữ
- **Trả lời thông minh**: Sử dụng OpenAI GPT để tạo phản hồi tự nhiên
- **Tích hợp Google Sheets**: Đọc danh sách video và cập nhật báo cáo
- **Giao diện thân thiện**: UI Streamlit với điều khiển real-time
- **Bảo mật**: Không lưu API key trong code, tuân thủ ToS
- **Linh hoạt**: Nhiều tùy chọn cấu hình và giới hạn an toàn

## 🚀 Cài đặt

### 1. Yêu cầu hệ thống

- Python 3.10 hoặc cao hơn
- Windows/macOS/Linux
- Kết nối internet ổn định

### 2. Cài đặt dependencies

```bash
# Clone hoặc tải về dự án
cd auto-reply-youtube

# Cài đặt Python packages
pip install -r requirements.txt

# Cài đặt Playwright browsers
playwright install chromium
```

### 3. Cấu hình

#### Tạo file .env
1. Sao chép `.env.example` thành `.env`
2. Cập nhật các giá trị trong file `.env`:

```bash
# OpenAI API Key (bắt buộc)
OPENAI_API_KEY=your_openai_api_key_here

# Google Sheets URL (bắt buộc)  
GOOGLE_SHEET_URL=https://docs.google.com/spreadsheets/d/YOUR_SHEET_ID/edit#gid=0

# Đường dẫn file service account cho sheets (tùy chọn, mặc định: sheets_service_account.json)
GOOGLE_SHEETS_CREDENTIALS_PATH=sheets_service_account.json
```

#### OpenAI API Key
1. Đăng ký tài khoản tại [OpenAI](https://platform.openai.com/)
2. Tạo API key trong phần API keys
3. Copy key vào file `.env`

#### Google APIs Setup
1. Truy cập [Google Cloud Console](https://console.cloud.google.com/)
2. Tạo project mới hoặc chọn project hiện có
3. Bật các API sau:
   - **YouTube Data API v3** (cho YouTube automation)
   - **Google Sheets API** (cho quản lý danh sách video)
   - **Google Drive API** (cho quyền truy cập sheets)

4. Tạo OAuth 2.0 Credentials:
   - Vào "Credentials" > "Create Credentials" > "OAuth 2.0 Client IDs"  
   - Chọn "Desktop application" hoặc "Web application"
   - Tải về file JSON credentials
   - **Đổi tên file thành `credentials.json`**
   - Đặt vào thư mục gốc của dự án

5. Tạo Service Account (cho Google Sheets):
   - Vào IAM & Admin > Service Accounts
   - Tạo service account mới  
   - Tải về file JSON credentials cho sheets
   - Chia sẻ Google Sheet với email service account (với quyền Editor)

**Lưu ý**: File `credentials.json` sẽ được dùng cho OAuth YouTube login. Service account riêng cho Google Sheets.

### 4. Chuẩn bị Google Sheet

Tạo Google Sheet với cấu trúc sau:

| video_url | updated_time | report |
|-----------|--------------|--------|
| https://www.youtube.com/watch?v=VIDEO_ID1 | | |
| https://www.youtube.com/watch?v=VIDEO_ID2 | | |

- **video_url**: URL video YouTube cần xử lý
- **updated_time**: Thời gian cập nhật (tự động)
- **report**: Báo cáo số lượng reply/comment (tự động)

## 🎯 Sử dụng

### 1. Khởi chạy ứng dụng

```bash
# Chạy ứng dụng
python main.py

# Hoặc chạy trực tiếp với streamlit
streamlit run streamlit_app.py
```

Ứng dụng sẽ mở tại: http://localhost:8501

### 2. Cấu hình

#### Environment Configuration
- **OpenAI API Key**: Tự động load từ file .env
- **Google Sheet URL**: Tự động load từ file .env  
- **Credentials**: Tự động tìm file credentials.json
- **LLM Model**: Chọn model (gpt-4o, gpt-4o-mini, etc.)
- **System Prompt**: Hướng dẫn cho AI về phong cách trả lời

#### Processing Options
- **Headless Mode**: Chạy browser ẩn (sau khi login)
- **Dry Run**: Chế độ thử nghiệm (không gửi reply thật)
- **Only Unreplied**: Chỉ trả lời comment chưa được kênh phản hồi

#### Limits & Delays
- **Max Replies per Video**: Giới hạn reply mỗi video
- **Max Replies per Run**: Giới hạn tổng reply mỗi lần chạy
- **Max Scroll Depth**: Số lần cuộn để tải comment
- **Reply Delays**: Khoảng thời gian delay giữa các thao tác

### 3. Quy trình sử dụng

1. **Login Google/YouTube**:
    - Click "Login with Google"
    - Sao chép link authorization và mở trong browser
    - Đăng nhập Google và chấp thuận quyền truy cập
    - Copy authorization code và paste vào ứng dụng
    - Token sẽ được lưu tự động cho lần sau

2. **Cấu hình**:
    - Kiểm tra Environment Configuration (phải có ✅ cho tất cả)
    - Chọn LLM model phù hợp  
    - Điều chỉnh system prompt theo ý muốn
    - Thiết lập giới hạn phù hợp

3. **Bắt đầu xử lý**:
    - Click "Start Processing"
    - Theo dõi logs và statistics real-time
    - Có thể dừng bất cứ lúc nào bằng "Stop Processing"

## ⚙️ Cấu hình nâng cao

### System Prompt Examples

**Phong cách thân thiện**:
```
Bạn là người quản lý kênh YouTube thân thiện và nhiệt tình. 
Luôn trả lời một cách tích cực, khuyến khích tương tác, 
và cảm ơn người xem đã quan tâm đến nội dung.
```

**Phong cách chuyên nghiệp**:
```
Bạn là đại diện chính thức của kênh YouTube. 
Trả lời một cách chuyên nghiệp, cung cấp thông tin hữu ích,
và duy trì hình ảnh thương hiệu tích cực.
```

### Tùy chỉnh Selectors

Nếu YouTube thay đổi giao diện, có thể cần cập nhật selectors trong `core/youtube.py`:

```python
# Comment containers
'ytd-comment-thread-renderer'

# Comment text
'#content-text'
'yt-formatted-string#content-text'

# Reply button
'button[aria-label*="Reply"]'
```

## 🛡️ Bảo mật & Tuân thủ

### Nguyên tắc bảo mật
- Không lưu API keys trong code
- Sử dụng biến môi trường hoặc input UI
- Session browser được mã hóa và lưu local

### Tuân thủ Terms of Service
- Delay ngẫu nhiên giữa các thao tác
- Giới hạn số lượng reply
- Mô phỏng hành vi người dùng thật
- Có thể tắt/bật dễ dàng

### Rate Limiting
- OpenAI API: Retry với exponential backoff
- Google Sheets API: Retry với delay
- YouTube: Delay ngẫu nhiên 800-2500ms

## 🔧 Troubleshooting

### Lỗi thường gặp

**"Failed to authenticate with Google Sheets"**
- Kiểm tra file credentials.json có đúng đường dẫn
- Đảm bảo service account có quyền truy cập sheet
- Kiểm tra internet connection

**"Login failed"**
- Thử đăng nhập thủ công trước
- Xóa file `assets/storage_state.json` và login lại
- Kiểm tra browser có bị chặn popup

**"Element not found"**
- YouTube có thể đã thay đổi giao diện
- Thử chế độ non-headless để debug
- Cập nhật selectors trong code

**"OpenAI API error"**
- Kiểm tra API key có đúng và còn credit
- Thử model khác (gpt-3.5-turbo thay vì gpt-4)
- Kiểm tra rate limits

### Debug Mode

Để debug, thiết lập:
- Headless = False
- Dry Run = True
- Max Replies = 1

📝 Setup Instructions:

1. Google Cloud Console

1. Bật APIs: YouTube Data API v3, Google Sheets API, Google Drive API
2. Tạo OAuth 2.0 credentials → download → rename to credentials.json
3. Tạo Service Account → download → rename to sheets_service_account.json

2. File Structure

YtubeReply/
├── credentials.json              # OAuth for YouTube
├── sheets_service_account.json   # Service Account for Sheets
├── .env                         # Environment variables
└── assets/
└── google_token.json        # Auto-saved OAuth token

3. Usage Flow

1. Run app → Click "Login with Google"
2. Copy auth URL → authorize in browser
3. Paste authorization code → automatic token save
4. Next run → auto-login with saved token!

Ứng dụng giờ sử dụng Google OAuth thay vì Playwright cho login, an toàn và ổn định hơn nhiều!
