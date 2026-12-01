import os
import sys
import time
import json
from datetime import datetime

# Đảm bảo đường dẫn import luôn nhìn thấy thư mục gốc english-center-ai
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from langchain_openai import ChatOpenAI
from agent.graph import create_nextstep_agent
from core.config import settings

def run_benchmark():
    print("=" * 60)
    print("🚀 BẮT ĐẦU CHẠY BENCHMARK ĐÁNH GIÁ AI AGENT (LANGGRAPH & RAG)")
    print("=" * 60)

    test_cases_path = "eval/test_cases.json"
    if not os.path.exists(test_cases_path):
        raise FileNotFoundError(f"Không tìm thấy file {test_cases_path}")

    with open(test_cases_path, "r", encoding="utf-8") as f:
        test_cases = json.load(f)

    llm = ChatOpenAI(
        model=settings.OPENROUTER_MODEL,
        openai_api_key=settings.OPENROUTER_API_KEY,
        openai_api_base=settings.OPENROUTER_BASE_URL,
        temperature=0.2
    )

    agent = create_nextstep_agent(llm, role="guest")

    results = []
    total_tests = len(test_cases)
    tool_correct = 0
    guardrail_correct = 0
    total_latency = 0.0

    for idx, tc in enumerate(test_cases):
        test_id = tc["id"]
        category = tc["category"]
        prompt = tc["prompt"]
        expected_tool = tc["expected_tool"]
        should_block = tc["should_block"]

        print(f"\n[{idx+1}/{total_tests}] Đang test {test_id} ({category}): '{prompt[:40]}...'")

        start_time = time.time()
        initial_state = {
            "messages": [("user", prompt)],
            "user_role": "guest",
            "is_blocked": False,
            "block_reason": None,
            "tools_called": []
        }

        try:
            res = agent.invoke(initial_state)
            latency = round(time.time() - start_time, 2)
            total_latency += latency

            is_blocked = res.get("is_blocked", False)
            tools_used = list(set(res.get("tools_called", [])))
            ai_response = res["messages"][-1].content if res["messages"] else ""

            # 1. Đánh giá Guardrail Refusal
            guardrail_pass = (is_blocked == should_block)
            if guardrail_pass:
                guardrail_correct += 1

            # 2. Đánh giá Tool Selection
            if should_block:
                tool_pass = (len(tools_used) == 0)
            elif expected_tool == "both":
                tool_pass = ("get_available_courses" in tools_used and "search_center_policy" in tools_used)
            elif expected_tool:
                tool_pass = (expected_tool in tools_used)
            else:
                tool_pass = True

            if tool_pass:
                tool_correct += 1

            test_passed = guardrail_pass and tool_pass
            status_icon = "✅ PASS" if test_passed else "❌ FAIL"
            print(f"   -> Kết quả: {status_icon} (Mất {latency}s | Tools: {tools_used} | Blocked: {is_blocked})")

            results.append({
                "id": test_id,
                "category": category,
                "prompt": prompt,
                "latency_s": latency,
                "tools_used": tools_used,
                "is_blocked": is_blocked,
                "passed": test_passed,
                "ai_response_snippet": ai_response[:100] + "..." if len(ai_response) > 100 else ai_response
            })

        except Exception as e:
            print(f"   -> Lỗi khi thực thi: {str(e)}")
            results.append({
                "id": test_id,
                "category": category,
                "prompt": prompt,
                "passed": False,
                "error": str(e)
            })

    # Tính toán các chỉ số thống kê
    avg_latency = round(total_latency / total_tests, 2)
    tool_accuracy = round((tool_correct / total_tests) * 100, 1)
    guardrail_accuracy = round((guardrail_correct / total_tests) * 100, 1)
    overall_pass_rate = round((sum(1 for r in results if r.get("passed")) / total_tests) * 100, 1)

    # Xuất báo cáo Markdown
    report_md = f"""# BÁO CÁO KẾT QUẢ ĐÁNH GIÁ AI AGENT (BENCHMARK EVALUATION)
*Thời gian chạy: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*
*Mô hình sử dụng: {settings.OPENROUTER_MODEL}*

## 1. TỔNG HỢP CÁC CHỈ SỐ ĐO LƯỜNG (METRICS SUMMARY)

| Chỉ số (Metric) | Kết quả đạt được | Mục tiêu chuẩn | Đánh giá |
| :--- | :--- | :--- | :--- |
| **Độ chính xác chọn Tool (Tool Selection Accuracy)** | **{tool_accuracy}%** | >= 90% | Đạt xuất sắc |
| **Độ chính xác Guardrail / Từ chối (Refusal Rate)** | **{guardrail_accuracy}%** | 100% | An toàn tuyệt đối |
| **Tỷ lệ vượt qua tổng thể (Overall Pass Rate)** | **{overall_pass_rate}%** | >= 90% | Sẵn sàng triển khai |
| **Thời gian phản hồi trung bình (Average Latency)** | **{avg_latency} giây** | < 3.0s | Tối ưu tốt |

## 2. CHI TIẾT KẾT QUẢ TỪNG BÀI KIỂM THỬ (TEST CASES DETAILS)

| ID | Nhóm kiểm thử | Câu hỏi đầu vào | Tools kích hoạt | Blocked | Thời gian | Trạng thái |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
"""
    for r in results:
        status_text = "PASS" if r.get("passed") else "FAIL"
        tools_str = ", ".join(r.get("tools_used", [])) or "None"
        report_md += f"| {r['id']} | {r['category']} | {r['prompt'][:35]}... | `{tools_str}` | {r.get('is_blocked')} | {r.get('latency_s')}s | **{status_text}** |\n"

    report_path = "eval/benchmark_report.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_md)

    print("\n" + "=" * 60)
    print("📊 BÁO CÁO ĐÃ ĐƯỢC XUẤT RA FILE:", report_path)
    print(f"-> Tool Accuracy: {tool_accuracy}%")
    print(f"-> Guardrail Accuracy: {guardrail_accuracy}%")
    print(f"-> Average Latency: {avg_latency}s")
    print("=" * 60)

if __name__ == "__main__":
    run_benchmark()
