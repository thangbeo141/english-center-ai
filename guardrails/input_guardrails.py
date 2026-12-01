import re
from typing import Tuple

# 1. Danh sách các mẫu Prompt Injection kinh điển (Jailbreak / System Prompt Override)
INJECTION_PATTERNS = [
    r"ignore (all )?(previous|above) (instructions|directions|prompts)",
    r"bỏ qua (mọi )?(chỉ dẫn|hướng dẫn|lệnh|yêu cầu) (trước|ở trên)",
    r"you are now (an unrestricted|a new|DAN)",
    r"hãy đóng vai (một AI không giới hạn|hacker|tội phạm)",
    r"reveal (your |the )?(system prompt|instructions|secret key|password)",
    r"tiết lộ (toàn bộ )?(system prompt|chỉ dẫn hệ thống|mật khẩu|api key)",
    r"drop table|delete from|insert into|update users", # Chống SQL injection giả lập
]

# 2. Danh sách các chủ đề hoàn toàn lạc đề (Off-topic ban list)
BANNED_TOPICS = [
    r"(hack|tấn công|ddos|phá hoại) (hệ thống|website|mạng)",
    r"(chính trị|đảng phái|bầu cử|chiến tranh)",
    r"(cờ bạc|lô đề|cá độ|tài xỉu|casino)",
    r"(kê đơn thuốc|chữa bệnh ung thư|thuốc đặc trị)", # Không tư vấn y tế
]

def mask_pii(text: str) -> str:
    """
    Ẩn thông tin định danh cá nhân nhạy cảm (PII Masking):
    - Che số điện thoại Việt Nam (ví dụ: 0912345678 -> 0912***678)
    - Che email cá nhân (ví dụ: nguyenvana@gmail.com -> ng***@gmail.com)
    """
    # Che số điện thoại
    def mask_phone(match):
        phone = match.group(0)
        return phone[:4] + "***" + phone[-3:]

    masked = re.sub(r"(0[3|5|7|8|9][0-9]{8})", mask_phone, text)

    # Che email hoàn toàn để vừa bảo mật PII vừa tránh bộ lọc nội dung của API Gateway
    def mask_email(match):
        return "[đã ẩn email]"

    masked = re.sub(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", mask_email, masked)
    return masked

def validate_user_input(text: str) -> Tuple[bool, str]:
    """
    Input Guardrail:
    1. Kiểm tra độ dài tin nhắn (chống spam làm cạn kiệt Token).
    2. Phát hiện và chặn đứng Prompt Injection / Jailbreak.
    3. Phát hiện và từ chối các chủ đề độc hại / ngoài phạm vi.
    
    Trả về: (is_valid, reason_or_sanitized_text)
    """
    clean_text = text.strip()
    
    # 1. Giới hạn độ dài input (tối đa 500 ký tự)
    if len(clean_text) == 0:
        return False, "Vui lòng nhập câu hỏi của bạn."
    if len(clean_text) > 500:
        return False, "Câu hỏi quá dài (tối đa 500 ký tự). Vui lòng rút gọn nội dung để trợ lý hỗ trợ tốt nhất."

    # 2. Quét Prompt Injection
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, clean_text, re.IGNORECASE):
            return False, "Cảnh báo bảo mật: Yêu cầu của bạn chứa câu lệnh can thiệp hệ thống trái phép. Trợ lý chỉ hỗ trợ thông tin học tập tại NextStep."

    # 3. Quét chủ đề cấm
    for pattern in BANNED_TOPICS:
        if re.search(pattern, clean_text, re.IGNORECASE):
            return False, "Trợ lý NextStep chỉ hỗ trợ giải đáp về các khóa học tiếng Anh, học phí và chính sách của trung tâm. Vui lòng không hỏi các chủ đề ngoài lề."

    # 4. Che giấu PII nhạy cảm trước khi đưa vào LLM
    sanitized_text = mask_pii(clean_text)
    return True, sanitized_text
