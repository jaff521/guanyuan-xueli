import io
from typing import Dict, Any, List
import openpyxl
from sqlalchemy.orm import Session
from app.models import EducationRecord
from app.security import hash_id_card, encrypt_id_card

MAX_IMPORT_ROWS = 5000
MAX_IMPORT_SIZE_BYTES = 10 * 1024 * 1024  # 10MB 上传上限（HTTP 层校验）

def generate_excel_template() -> io.BytesIO:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "学历证书导入模板"
    headers = [
        "姓名*", "证件号码*", "证书编号*", "性别", "出生日期",
        "院校名称*", "专业名称", "学历层次", "学习形式",
        "入学日期", "毕业日期", "毕结业结论", "学制年限", "主考机构"
    ]
    ws.append(headers)
    ws.append([
        "示例张三", "110101199003072345", "G20240001", "男", "1990-03-07",
        "华东师范大学", "汉语言文学", "本科", "普通全日制",
        "2018-09-01", "2022-06-30", "毕业", "4年", "华东师范大学"
    ])
    stream = io.BytesIO()
    wb.save(stream)
    stream.seek(0)
    return stream

def import_education_excel(db: Session, file_bytes: bytes) -> Dict[str, Any]:
    wb = openpyxl.load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True)
    ws = wb.active
    
    created_count = 0
    updated_count = 0
    errors: List[str] = []

    row_iterator = ws.iter_rows(values_only=True)
    try:
        header = next(row_iterator)
    except StopIteration:
        return {"created": 0, "updated": 0, "errors": ["Excel 文件为空或未包含数据行"]}

    for row_idx, row in enumerate(row_iterator, start=2):
        if row_idx - 1 > MAX_IMPORT_ROWS:
            errors.append(f"单次导入超出最大行数限制 ({MAX_IMPORT_ROWS} 行)，后续行已截断")
            break
        if not any(row):
            continue  # 跳过完全空行
        
        name = str(row[0]).strip() if row[0] is not None else ""
        id_card = str(row[1]).strip() if len(row) > 1 and row[1] is not None else ""
        cert_no = str(row[2]).strip() if len(row) > 2 and row[2] is not None else ""
        institution = str(row[5]).strip() if len(row) > 5 and row[5] is not None else ""

        if not (name and id_card and cert_no and institution):
            errors.append(f"第 {row_idx} 行：缺少必填字段（姓名、证件号码、证书编号或院校名称）")
            continue

        gender = str(row[3]).strip() if len(row) > 3 and row[3] is not None else None
        birth_date = str(row[4]).strip() if len(row) > 4 and row[4] is not None else None
        major = str(row[6]).strip() if len(row) > 6 and row[6] is not None else None
        edu_level = str(row[7]).strip() if len(row) > 7 and row[7] is not None else None
        study_type = str(row[8]).strip() if len(row) > 8 and row[8] is not None else None
        adm_date = str(row[9]).strip() if len(row) > 9 and row[9] is not None else None
        grad_date = str(row[10]).strip() if len(row) > 10 and row[10] is not None else None
        conclusion = str(row[11]).strip() if len(row) > 11 and row[11] is not None else None
        duration = str(row[12]).strip() if len(row) > 12 and row[12] is not None else None
        examining = str(row[13]).strip() if len(row) > 13 and row[13] is not None else None

        id_hash = hash_id_card(id_card)
        id_enc = encrypt_id_card(id_card)

        existing = db.query(EducationRecord).filter_by(certificate_no=cert_no).first()
        if existing:
            existing.name = name
            existing.id_card_hash = id_hash
            existing.id_card_enc = id_enc
            existing.institution_name = institution
            existing.major = major
            existing.gender = gender
            existing.birth_date = birth_date
            existing.education_level = edu_level
            existing.study_type = study_type
            existing.admission_date = adm_date
            existing.graduation_date = grad_date
            existing.conclusion = conclusion
            existing.duration_years = duration
            existing.examining_body = examining
            # 覆盖更新时保留原作废状态，避免批量导入静默“复活”已作废证书
            updated_count += 1
        else:
            rec = EducationRecord(
                name=name,
                id_card_hash=id_hash,
                id_card_enc=id_enc,
                certificate_no=cert_no,
                institution_name=institution,
                major=major,
                gender=gender,
                birth_date=birth_date,
                education_level=edu_level,
                study_type=study_type,
                admission_date=adm_date,
                graduation_date=grad_date,
                conclusion=conclusion,
                duration_years=duration,
                examining_body=examining,
                status=1
            )
            db.add(rec)
            created_count += 1

    db.commit()
    return {"created": created_count, "updated": updated_count, "errors": errors}
