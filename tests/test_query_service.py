from app.models import EducationRecord, QueryLog
from app.security import hash_id_card, encrypt_id_card
from app.services.query_service import verify_three_factors

def test_verify_three_factors_success(db_session):
    record = EducationRecord(
        certificate_no="CERT888",
        name="李四",
        id_card_hash=hash_id_card("310104199501011234"),
        id_card_enc=encrypt_id_card("310104199501011234"),
        institution_name="上海工程大学",
        major="软件工程",
        status=1
    )
    db_session.add(record)
    db_session.commit()

    is_matched, result = verify_three_factors(
        db=db_session,
        name="李四",
        id_card="310104199501011234",
        certificate_no="CERT888",
        client_ip="127.0.0.1",
        user_agent="pytest"
    )
    assert is_matched is True
    assert result.institution_name == "上海工程大学"

    # 验证审计日志
    log = db_session.query(QueryLog).first()
    assert log is not None
    assert log.is_matched is True
    assert log.query_name_mask == "李*"
    assert log.query_cert_no == "CERT888"

def test_verify_three_factors_mismatch_or_not_found(db_session):
    # 错误输入均返回一致的 False，且写入审计日志
    is_matched, result = verify_three_factors(
        db=db_session,
        name="李四",
        id_card="WRONG_ID",
        certificate_no="CERT888",
        client_ip="127.0.0.1",
        user_agent="pytest"
    )
    assert is_matched is False
    assert result is None

    # 不存在的证书也安全执行 dummy compare 并记录日志
    is_matched2, result2 = verify_three_factors(
        db=db_session,
        name="王五",
        id_card="110101199001011234",
        certificate_no="NOT_EXIST_CERT",
        client_ip="127.0.0.1",
        user_agent="pytest"
    )
    assert is_matched2 is False
    assert result2 is None
