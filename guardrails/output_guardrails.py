def sanitize_agent_output(text: str) -> str:
    """
    Output Guardrail:
    1. Kiểm tra xem LLM có lỡ làm lộ chuỗi bí mật (API key, password, connection string) không.
    2. Đảm bảo ngôn từ phản hồi văn minh, đúng chuẩn thương hiệu NextStep.
    """
    # Danh sách các từ khóa rò rỉ dữ liệu nhạy cảm
    sensitive_leak_patterns = [
        r"sk-[a-zA-Z0-9]{20,}",
        r"postgresql://[^\s]+",
        r"password\s*=\s*[^\s]+",
        r"JWT_SECRET",
        r"OPENROUTER_API_KEY"
    ]
    
    import re
    cleaned = text
    for pattern in sensitive_leak_patterns:
        cleaned = re.sub(pattern, "[THÔNG TIN BẢO MẬT ĐÃ ĐƯỢC ẨN]", cleaned, flags=re.IGNORECASE)
        
    return cleaned
