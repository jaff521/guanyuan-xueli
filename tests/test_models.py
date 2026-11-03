from app.models import EducationRecord, AdminUser, SystemConfig, QueryLog

def test_create_education_record(db_session):
    record = EducationRecord(
        certificate_no="G2024001",
        name="张三",
        id_card_hash="mock_hash_123",
        id_card_enc="mock_enc_123",
        institution_name="华东技术大学",
        major="计算机科学与技术",
        education_level="本科",
        study_type="普通全日制",
        conclusion="毕业",
        status=1
    )
    db_session.add(record)
    db_session.commit()
    
    fetched = db_session.query(EducationRecord).filter_by(certificate_no="G2024001").first()
    assert fetched is not None
    assert fetched.name == "张三"
    assert fetched.status == 1

def test_create_admin_user_and_query_log(db_session):
    admin = AdminUser(
        username="admin",
        password_hash="mock_hash",
        role="superadmin",
        is_active=True
    )
    log = QueryLog(
        log_type="public_query",
        query_name_mask="张*",
        query_id_card_mask="310115********1234",
        query_cert_no="G2024001",
        is_matched=True,
        client_ip="127.0.0.1",
        user_agent="pytest"
    )
    cfg = SystemConfig(
        config_key="SITE_TITLE",
        config_value="学历查询"
    )
    db_session.add_all([admin, log, cfg])
    db_session.commit()

    assert db_session.query(AdminUser).count() == 1
    assert db_session.query(QueryLog).count() == 1
    assert db_session.query(SystemConfig).count() == 1
