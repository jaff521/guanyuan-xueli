"""
真实数据模拟与系统端到端全链路操作脚本
Real Operations & Data Simulation Script
"""
import os
import sys
import io
import openpyxl
from datetime import datetime

# 将项目根目录加入模块搜索路径
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database import Base, engine, SessionLocal
from app.models import AdminUser, EducationRecord, QueryLog
from app.seed import init_database
from app.services.excel_service import import_education_excel, generate_excel_template
from app.services.query_service import verify_three_factors
from app.security import generate_qr_token, verify_qr_token, mask_id_card, mask_name

REALISTIC_DATASET = [
    {
        "name": "陈思远",
        "id_card": "110108199503152018",
        "cert_no": "PKU20210001",
        "gender": "男",
        "birth_date": "1995-03-15",
        "institution": "北京大学",
        "major": "计算机科学与技术",
        "level": "硕士",
        "study_type": "普通全日制",
        "adm_date": "2018-09-01",
        "grad_date": "2021-06-30",
        "conclusion": "毕业",
        "duration": "3年",
        "examining": "北京大学学位评定委员会"
    },
    {
        "name": "林雨桐",
        "id_card": "310115199708223429",
        "cert_no": "THU20230002",
        "gender": "女",
        "birth_date": "1997-08-22",
        "institution": "清华大学",
        "major": "人工智能与自动化",
        "level": "博士",
        "study_type": "普通全日制",
        "adm_date": "2019-09-01",
        "grad_date": "2023-07-01",
        "conclusion": "毕业",
        "duration": "4年",
        "examining": "清华大学"
    },
    {
        "name": "张建国",
        "id_card": "32010619921105481X",
        "cert_no": "FDU20140003",
        "gender": "男",
        "birth_date": "1992-11-05",
        "institution": "复旦大学",
        "major": "金融学",
        "level": "本科",
        "study_type": "普通全日制",
        "adm_date": "2010-09-01",
        "grad_date": "2014-06-25",
        "conclusion": "毕业",
        "duration": "4年",
        "examining": "复旦大学"
    },
    {
        "name": "买买提·吐尔逊",
        "id_card": "650102199602181132",
        "cert_no": "ZJU20200004",
        "gender": "男",
        "birth_date": "1996-02-18",
        "institution": "浙江大学",
        "major": "机械工程",
        "level": "本科",
        "study_type": "普通全日制",
        "adm_date": "2016-09-01",
        "grad_date": "2020-06-30",
        "conclusion": "毕业",
        "duration": "4年",
        "examining": "浙江大学"
    },
    {
        "name": "Elena Rostova",
        "id_card": "E84729104",
        "cert_no": "SJTU20220005",
        "gender": "女",
        "birth_date": "1998-05-12",
        "institution": "上海交通大学",
        "major": "国际经济与贸易",
        "level": "硕士",
        "study_type": "全日制留学生",
        "adm_date": "2020-09-01",
        "grad_date": "2022-06-30",
        "conclusion": "毕业",
        "duration": "2年",
        "examining": "上海交通大学"
    },
    {
        "name": "郭少华",
        "id_card": "340104199409183315",
        "cert_no": "USTC20220006",
        "gender": "男",
        "birth_date": "1994-09-18",
        "institution": "中国科学技术大学",
        "major": "量子信息物理",
        "level": "博士",
        "study_type": "普通全日制",
        "adm_date": "2017-09-01",
        "grad_date": "2022-06-30",
        "conclusion": "毕业",
        "duration": "5年",
        "examining": "中国科学技术大学"
    },
    {
        "name": "周若涵",
        "id_card": "420106200004125827",
        "cert_no": "WHU20220007",
        "gender": "女",
        "birth_date": "2000-04-12",
        "institution": "武汉大学",
        "major": "遥感科学与技术",
        "level": "本科",
        "study_type": "普通全日制",
        "adm_date": "2018-09-01",
        "grad_date": "2022-06-28",
        "conclusion": "毕业",
        "duration": "4年",
        "examining": "武汉大学"
    },
    {
        "name": "赵崇明",
        "id_card": "230103199307081519",
        "cert_no": "HIT20190008",
        "gender": "男",
        "birth_date": "1993-07-08",
        "institution": "哈尔滨工业大学",
        "major": "航天航空工程",
        "level": "硕士",
        "study_type": "普通全日制",
        "adm_date": "2016-09-01",
        "grad_date": "2019-07-05",
        "conclusion": "毕业",
        "duration": "3年",
        "examining": "哈尔滨工业大学"
    }
]

def run_simulation():
    print("=" * 70)
    print("🚀 开始学历核验系统真实数据模拟与端到端测试")
    print("=" * 70)

    # 1. 确保数据库结构与种子
    os.makedirs("data", exist_ok=True)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        init_database(db)
        admin = db.query(AdminUser).first()
        print(f"✅ [Step 1] 数据库已就绪，默认超管账号: {admin.username} (角色: {admin.role})")

    # 2. 生成模拟真实 Excel 文件
    excel_path = "data/simulated_students_2026.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "学历证书导入模板"
    headers = [
        "姓名*", "证件号码*", "证书编号*", "性别", "出生日期",
        "院校名称*", "专业名称", "学历层次", "学习形式",
        "入学日期", "毕业日期", "毕结业结论", "学制年限", "主考机构"
    ]
    ws.append(headers)
    for s in REALISTIC_DATASET:
        ws.append([
            s["name"], s["id_card"], s["cert_no"], s["gender"], s["birth_date"],
            s["institution"], s["major"], s["level"], s["study_type"],
            s["adm_date"], s["grad_date"], s["conclusion"], s["duration"], s["examining"]
        ])
    wb.save(excel_path)
    print(f"✅ [Step 2] 已生成标准模拟 Excel 文件: {excel_path} (包含 8 位名校学生)")

    # 3. 执行流式批量导入与 Upsert
    with open(excel_path, "rb") as f:
        file_bytes = f.read()

    with SessionLocal() as db:
        stats = import_education_excel(db, file_bytes)
        print(f"✅ [Step 3] 批量 Excel 导入完成: 新增 {stats['created']} 条, 更新 {stats['updated']} 条, 错误 {len(stats['errors'])} 项")

    # 4. 执行公众端精准三要素核验（命中）
    with SessionLocal() as db:
        # 查询清华大学林雨桐博士
        target = REALISTIC_DATASET[1]
        is_matched, record = verify_three_factors(
            db=db,
            name=target["name"],
            id_card=target["id_card"],
            certificate_no=target["cert_no"],
            client_ip="180.168.10.25",
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"
        )
        assert is_matched is True and record is not None
        qr_token = generate_qr_token(record.id, record.certificate_no)
        print(f"✅ [Step 4.1] 公众端查询成功！")
        print(f"   - 姓名: {record.name} (脱敏: {mask_name(record.name)})")
        print(f"   - 证件号脱敏: {mask_id_card(target['id_card'])}")
        print(f"   - 证书编号: {record.certificate_no}")
        print(f"   - 院校机构: {record.institution_name} ({record.major} - {record.education_level})")
        print(f"   - 毕结结论: {record.conclusion}")
        print(f"   - 防伪直通 Token: {qr_token[:32]}...")

        # 验真直通 Token
        valid, payload = verify_qr_token(qr_token)
        assert valid is True
        print(f"   - 二维码扫码验真: 验签通过，载荷对应 ID: {payload['id']}, 证书号: {payload['cert_no']}")

        # 查询留学生护照
        target_intl = REALISTIC_DATASET[4]
        is_matched_intl, record_intl = verify_three_factors(
            db=db,
            name=target_intl["name"],
            id_card=target_intl["id_card"],
            certificate_no=target_intl["cert_no"],
            client_ip="180.168.10.25"
        )
        assert is_matched_intl is True and record_intl is not None
        print(f"✅ [Step 4.2] 留学生护照查验成功: {record_intl.name} | {record_intl.institution_name} | {record_intl.major}")

    # 5. 执行公众端防撞库与时序盲化比对（未命中）
    with SessionLocal() as db:
        is_matched_fake, record_fake = verify_three_factors(
            db=db,
            name="张三",
            id_card="110101199001011234",
            certificate_no="NOT_EXIST_CERT_000",
            client_ip="203.0.113.88"
        )
        assert is_matched_fake is False and record_fake is None
        print("✅ [Step 5] 攻击/错误输入测试: 成功触发时序盲化 Dummy Compare，返回统一空结果，记录脱敏审计日志")

    # 6. 软删除作废与防静默复活测试
    with SessionLocal() as db:
        rec_to_revoke = db.query(EducationRecord).filter_by(certificate_no="PKU20210001").first()
        rec_to_revoke.status = 0
        db.commit()
        print(f"✅ [Step 6.1] 管理员作废证书: {rec_to_revoke.certificate_no} (status置0)")

        # 公众端查验该证书 -> 立即不可查
        m, r = verify_three_factors(db, "陈思远", "110108199503152018", "PKU20210001", client_ip="127.0.0.1")
        assert m is False and r is None
        print("   - 公众端核验已被作废的证书: 查验未命中 (安全拒止)")

        # 重新导入 Excel 进行 Upsert 覆盖
        stats_reimport = import_education_excel(db, file_bytes)
        db.refresh(rec_to_revoke)
        assert rec_to_revoke.status == 0
        print(f"✅ [Step 6.2] 再次批量导入同一 Excel (更新 {stats_reimport['updated']} 条):")
        print("   - 核心安全规则校验: 作废证书 status 仍保持为 0，未被静默复活！")

        # 重新生效
        rec_to_revoke.status = 1
        db.commit()
        print("   - 管理员手动恢复生效成功")

    # 7. 审计日志检查
    with SessionLocal() as db:
        logs = db.query(QueryLog).order_by(QueryLog.id.desc()).limit(5).all()
        print(f"✅ [Step 7] 安全审计日志 (最新 {len(logs)} 条):")
        for idx, l in enumerate(logs, 1):
            print(f"   [{idx}] IP: {l.client_ip:15} | 证书: {l.query_cert_no:16} | 姓名: {l.query_name_mask:6} | 证件: {l.query_id_card_mask:18} | 命中: {l.is_matched}")

    print("=" * 70)
    print("🎉 真实操作与数据模拟全链路测试圆满成功！")
    print("=" * 70)

if __name__ == "__main__":
    run_simulation()
