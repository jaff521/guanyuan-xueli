from typing import Tuple, Optional
from sqlalchemy.orm import Session
from app.models import EducationRecord, QueryLog
from app.security import (
    hash_id_card,
    mask_name,
    mask_id_card,
    constant_time_compare,
    perform_dummy_compare
)

def verify_three_factors(
    db: Session,
    name: str,
    id_card: str,
    certificate_no: str,
    client_ip: str,
    user_agent: str = ""
) -> Tuple[bool, Optional[EducationRecord]]:
    clean_name = name.strip()
    clean_cert = certificate_no.strip()
    computed_id_hash = hash_id_card(id_card)

    # 1. 唯一索引命中记录
    record = db.query(EducationRecord).filter(
        EducationRecord.certificate_no == clean_cert,
        EducationRecord.status == 1
    ).first()

    is_matched = False
    if record:
        # 常量时间验证姓名与证件哈希
        match_id = constant_time_compare(record.id_card_hash, computed_id_hash)
        match_name = constant_time_compare(record.name, clean_name)
        if match_id and match_name:
            is_matched = True
    else:
        # 空结果时序盲化（抹平分叉网络耗时差异）
        perform_dummy_compare(computed_id_hash, clean_name)

    # 2. 写入审计日志（脱敏存储）
    log = QueryLog(
        log_type="public_query",
        query_name_mask=mask_name(clean_name),
        query_id_card_mask=mask_id_card(id_card),
        query_cert_no=clean_cert,
        is_matched=is_matched,
        export_count=0,
        client_ip=client_ip,
        user_agent=user_agent[:250] if user_agent else ""
    )
    db.add(log)
    db.commit()

    return is_matched, (record if is_matched else None)
