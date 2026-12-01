import os
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# Đăng ký font tiếng Việt Arial có sẵn trên Windows
font_path = "C:/Windows/Fonts/arial.ttf"
font_bold_path = "C:/Windows/Fonts/arialbd.ttf"
pdfmetrics.registerFont(TTFont("Arial", font_path))
pdfmetrics.registerFont(TTFont("Arial-Bold", font_bold_path))

def generate_pdf():
    os.makedirs("data", exist_ok=True)
    pdf_path = "data/noi_quy_chinh_sach_nextstep.pdf"
    
    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=letter,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40
    )
    
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        name="TitleStyle",
        fontName="Arial-Bold",
        fontSize=18,
        leading=22,
        alignment=1, # Center
        textColor=colors.HexColor("#1A365D")
    )
    
    subtitle_style = ParagraphStyle(
        name="SubtitleStyle",
        fontName="Arial",
        fontSize=11,
        leading=15,
        alignment=1,
        textColor=colors.HexColor("#4A5568")
    )
    
    h1_style = ParagraphStyle(
        name="H1Style",
        fontName="Arial-Bold",
        fontSize=13,
        leading=17,
        textColor=colors.HexColor("#2B6CB0"),
        spaceBefore=12,
        spaceAfter=6
    )
    
    body_style = ParagraphStyle(
        name="BodyStyle",
        fontName="Arial",
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#2D3748"),
        spaceAfter=6
    )
    
    bullet_style = ParagraphStyle(
        name="BulletStyle",
        fontName="Arial",
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#2D3748"),
        leftIndent=15,
        spaceAfter=4
    )

    story = []
    
    story.append(Paragraph("TRUNG TÂM TIẾNG ANH NEXTSTEP", title_style))
    story.append(Paragraph("QUY CHẾ HOẠT ĐỘNG, NỘI QUY HỌC TẬP & CHÍNH SÁCH QUYỀN LỢI HỌC VIÊN", subtitle_style))
    story.append(Paragraph("<i>(Áp dụng chính thức từ năm học 2026 cho tất cả các cơ sở đào tạo)</i>", subtitle_style))
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#2B6CB0"), spaceAfter=15))
    
    # Điều 1
    story.append(Paragraph("ĐIỀU 1: QUY ĐỊNH CHUYÊN CẦN VÀ NGHỈ HỌC", h1_style))
    story.append(Paragraph("1.1. Học viên phải tham gia tối thiểu 80% tổng số buổi học của khóa để đảm bảo tiếp thu đầy đủ kiến thức và kỹ năng.", body_style))
    story.append(Paragraph("1.2. <b>Nghỉ học có phép:</b> Học viên cần báo trước ít nhất 04 tiếng qua hotline hoặc fanpage chính thức. Học viên sẽ được gửi tài liệu, bài tập và video ghi lại buổi học (nếu lớp học có ghi hình).", bullet_style))
    story.append(Paragraph("1.3. <b>Nghỉ học không phép:</b> Nếu học viên nghỉ quá 03 buổi không phép, trung tâm sẽ từ chối áp dụng chính sách Cam kết chuẩn đầu ra.", bullet_style))
    
    # Điều 2
    story.append(Paragraph("ĐIỀU 2: CHÍNH SÁCH BẢO LƯU KHÓA HỌC", h1_style))
    story.append(Paragraph("2.1. Mỗi học viên được quyền xin bảo lưu khóa học tối đa <b>01 lần</b> trên mỗi khóa học đã đăng ký.", body_style))
    story.append(Paragraph("2.2. <b>Thời hạn bảo lưu:</b> Thời gian bảo lưu tối đa là <b>06 tháng</b> kể từ ngày đơn xin bảo lưu được trung tâm phê duyệt.", bullet_style))
    story.append(Paragraph("2.3. <b>Điều kiện bảo lưu:</b> Học viên phải thông báo bằng văn bản hoặc email trước tối thiểu 03 ngày làm việc trước buổi học dự định bắt đầu bảo lưu.", bullet_style))
    story.append(Paragraph("2.4. <b>Lệ phí bảo lưu:</b> Hoàn toàn <b>MIỄN PHÍ</b> nếu học viên có lý do chính đáng (bệnh tật có xác nhận của cơ sở y tế, công tác xa hoặc vướng lịch thi học kỳ). Nếu không có lý do chính đáng, mức phí bảo lưu là 200.000 VNĐ.", bullet_style))
    story.append(Paragraph("2.5. Hết thời hạn 06 tháng bảo lưu, nếu học viên không quay lại đăng ký lớp mới, suất bảo lưu sẽ tự động hết hiệu lực.", bullet_style))

    # Điều 3
    story.append(Paragraph("ĐIỀU 3: CHÍNH SÁCH HOÀN TRẢ HỌC PHÍ", h1_style))
    story.append(Paragraph("3.1. <b>Hoàn 100% học phí:</b> Áp dụng khi học viên thông báo rút hồ sơ trước ngày khai giảng tối thiểu 03 ngày làm việc (trừ 100.000 VNĐ phí hành chính và tài liệu đã nhận).", bullet_style))
    story.append(Paragraph("3.2. <b>Hoàn 50% học phí:</b> Áp dụng khi học viên có nguyện vọng rút học phí trong vòng 07 ngày đầu tiên tính từ ngày khai giảng khóa học.", bullet_style))
    story.append(Paragraph("3.3. <b>Từ chối hoàn phí:</b> Sau 14 ngày kể từ ngày khai giảng, trung tâm NextStep <b>không hoàn lại học phí</b> dưới bất kỳ hình thức nào. Tuy nhiên, học viên có thể chuyển học phí thành suất bảo lưu hoặc làm thủ tục nhượng quyền học cho người thân, bạn bè.", bullet_style))

    # Điều 4
    story.append(Paragraph("ĐIỀU 4: CHÍNH SÁCH CAM KẾT CHUẨN ĐẦU RA (IELTS & TOEIC)", h1_style))
    story.append(Paragraph("4.1. Áp dụng cho các khóa học: <i>Luyện thi IELTS mục tiêu 7.5+</i> và <i>Luyện thi TOEIC mục tiêu 450 - 650+</i>.", body_style))
    story.append(Paragraph("4.2. <b>Quyền lợi cam kết:</b> Nếu học viên tham gia kỳ thi quốc tế chính thức trong vòng 45 ngày sau khi hoàn thành khóa học mà không đạt band điểm mục tiêu cam kết, học viên sẽ được <b>HỌC LẠI MIỄN PHÍ 100%</b> khóa học đó ở khóa kế tiếp.", bullet_style))
    story.append(Paragraph("4.3. <b>Điều kiện để được học lại miễn phí:</b>", bullet_style))
    story.append(Paragraph("- Tham gia tối thiểu 90% tổng số buổi học trên lớp.", bullet_style))
    story.append(Paragraph("- Hoàn thành tối thiểu 95% bài tập về nhà và đạt điểm trung bình các bài kiểm tra định kỳ từ 6.5 trở lên.", bullet_style))

    # Điều 5
    story.append(Paragraph("ĐIỀU 5: HỌC THỬ VÀ CHUYỂN ĐỔI LỚP HỌC", h1_style))
    story.append(Paragraph("5.1. <b>Học thử:</b> Học viên mới được quyền tham gia 01 buổi học thử miễn phí để trải nghiệm phương pháp giảng dạy trước khi quyết định đóng học phí.", bullet_style))
    story.append(Paragraph("5.2. <b>Chuyển lớp:</b> Học viên được hỗ trợ đổi lớp hoặc đổi ca học tối đa 02 lần/khóa học nếu lớp học mới còn chỗ trống và trình độ tương đương.", bullet_style))

    doc.build(story)
    print(f"PDF generated successfully at {pdf_path}")

if __name__ == "__main__":
    generate_pdf()
