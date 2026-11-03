import io
import openpyxl
from app.services.excel_service import import_education_excel, generate_excel_template
from app.models import EducationRecord

def test_generate_and_import_excel(db_session):
    # 1. 验证模板生成
    template_stream = generate_excel_template()
    assert template_stream is not None
    wb_read = openpyxl.load_workbook(template_stream, read_only=True)
    assert wb_read.active.title == "学历证书导入模板"

    # 2. 创建测试 Excel 内存流
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append([
        "姓名*", "证件号码*", "证书编号*", "性别", "出生日期",
        "院校名称*", "专业名称", "学历层次", "学习形式",
        "入学日期", "毕业日期", "毕结业结论"
    ])
    ws.append([
        "王五", "110101199201012345", "CERT_EXCEL_01", "男", "1992-01-01",
        "北京理工大学", "软件工程", "本科", "普通全日制",
        "2010-09-01", "2014-07-01", "毕业"
    ])
    stream = io.BytesIO()
    wb.save(stream)
    stream.seek(0)
    content = stream.read()

    # 3. 导入新增
    stats = import_education_excel(db_session, content)
    assert stats["created"] == 1
    assert stats["updated"] == 0
    assert stats["errors"] == []

    rec = db_session.query(EducationRecord).filter_by(certificate_no="CERT_EXCEL_01").first()
    assert rec is not None
    assert rec.name == "王五"
    assert rec.institution_name == "北京理工大学"

    # 4. 再次导入相同证书编号（验证 Upsert 覆盖更新）
    wb2 = openpyxl.Workbook()
    ws2 = wb2.active
    ws2.append([
        "姓名*", "证件号码*", "证书编号*", "性别", "出生日期",
        "院校名称*", "专业名称", "学历层次", "学习形式",
        "入学日期", "毕业日期", "毕结业结论"
    ])
    ws2.append([
        "王五修改", "110101199201012345", "CERT_EXCEL_01", "男", "1992-01-01",
        "北京航空航天大学", "计算机", "硕士", "普通全日制",
        "2014-09-01", "2017-07-01", "毕业"
    ])
    stream2 = io.BytesIO()
    wb2.save(stream2)
    stream2.seek(0)

    stats2 = import_education_excel(db_session, stream2.read())
    assert stats2["created"] == 0
    assert stats2["updated"] == 1

    rec_updated = db_session.query(EducationRecord).filter_by(certificate_no="CERT_EXCEL_01").first()
    assert rec_updated.name == "王五修改"
    assert rec_updated.institution_name == "北京航空航天大学"
