import re
from typing import Optional
from pydantic import BaseModel, Field, field_validator

class QueryRequestSchema(BaseModel):
    name: str = Field(..., min_length=1, max_length=50, description="姓名")
    id_card: str = Field(..., min_length=4, max_length=30, description="证件号码")
    certificate_no: str = Field(..., min_length=4, max_length=64, description="证书编号")
    consent: Optional[bool] = Field(True, description="个人信息查询须知同意确认")

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        s = v.strip()
        # 允许汉字、英文和少数民族间隔符
        if not re.match(r"^[\u4e00-\u9fa5a-zA-Z·\s]{1,50}$", s):
            raise ValueError("姓名格式包含非法字符")
        return s

    @field_validator("id_card")
    @classmethod
    def validate_id_card(cls, v: str) -> str:
        s = v.strip()
        # 仅允许身份证（数字 + 末位 X/x）或护照等字母数字编号，长度 4~30，白名单拒止特殊字符
        if not re.match(r"^[0-9A-Za-zXx]{4,30}$", s):
            raise ValueError("证件号码格式无效")
        return s

    @field_validator("certificate_no")
    @classmethod
    def validate_cert(cls, v: str) -> str:
        s = v.strip()
        if not re.match(r"^[a-zA-Z0-9\-_]{4,64}$", s):
            raise ValueError("证书编号格式无效")
        return s

class CertificateCreateSchema(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    id_card: str = Field(..., min_length=4, max_length=30)
    certificate_no: str = Field(..., min_length=4, max_length=64)
    institution_name: str = Field(..., min_length=1, max_length=128)
    major: Optional[str] = None
    gender: Optional[str] = None
    birth_date: Optional[str] = None
    education_level: Optional[str] = None
    study_type: Optional[str] = None
    admission_date: Optional[str] = None
    graduation_date: Optional[str] = None
    conclusion: Optional[str] = "毕业"
    duration_years: Optional[str] = None
    examining_body: Optional[str] = None

class CertificateUpdateSchema(BaseModel):
    name: Optional[str] = None
    id_card: Optional[str] = None
    institution_name: Optional[str] = None
    major: Optional[str] = None
    gender: Optional[str] = None
    birth_date: Optional[str] = None
    education_level: Optional[str] = None
    study_type: Optional[str] = None
    admission_date: Optional[str] = None
    graduation_date: Optional[str] = None
    conclusion: Optional[str] = None
    duration_years: Optional[str] = None
    examining_body: Optional[str] = None
    status: Optional[int] = None
