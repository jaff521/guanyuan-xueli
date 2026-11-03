# 学历/证书查询系统技术架构与系统设计方案

> **项目名称**：学历证书全国核验查询系统  
> **设计对标**：[参考站点（技能人才评价证书全国查询系统）](http://wdpxxx.wmnr.cn/)  
> **文档版本**：v1.4.0 (统一鉴权口径、剔除冗余索引、软删除规范、WAL安全备份与合规加固)  
> **编制日期**：2026-11-03  
> **适用场景**：团队内部技术方案评审、产品/业务需求确认、开会决策讨论  

---

## 1. 项目背景与目标

### 1.1 背景概述
为满足教育培训机构、院校或企业对学员学历、结业证书、技能评定证书等数字化凭证的线上核验需求，计划建设一套安全、轻量、高可用、易维护的**学历证书在线查询与核验系统**。系统整体交互模式与视觉呈现参考公信力查询系统（对标 `http://wdpxxx.wmnr.cn/`），兼顾桌面端与移动端访问体验。

### 1.2 建设目标
1. **公众核验端**：
   - 提供极简、直观、响应式的查询界面。
   - 实现**三要素精确匹配**（姓名 + 证件号码 + 证书编号），严防数据撞库遍历。
   - 结果呈现采用**标准卡片式双列流式布局**，支持防伪水印、二维码溯源、以及一键打印/导出证明文件。
2. **后台管理端**：
   - 证书数据全生命周期管理（单条录入、编辑修改、状态作废/生效）。为确保审计痕迹不可抵赖与防伪追溯，系统全面实行软删除（作废即 `status=0`），物理数据库禁止硬删除 DELETE 操作。
   - 提供**Excel 批量导入/导出**（含导出审计），支持数万条数据的快速录入与容错校验。
   - 具备完备的管理员鉴权（基于 HttpOnly Secure Cookie 的 JWT 认证）与查询访问审计日志，支持请求频控与人机验证。
3. **架构与运维指标**：
   - **轻量低耦合**：支持单机单进程极简部署，亦支持 Docker 容器化快速编排。
   - **高性能响应**：目标为单次核验 P95 响应时间 < 100ms（目标值，上线前需压测验证）；Excel 导入目标支持万级记录（待压测）。
   - **高安全性**：敏感信息脱敏显示、防爬虫限流、全站 HTTPS 加密。

---

## 2. 核心业务流程设计

### 2.1 公众查询核验流程
```mermaid
flowchart TD
    Start([用户访问查询首页]) --> Input[输入: 姓名 + 证件号码 + 证书编号]
    Input --> SecurityCheck{人机校验 / 频控校验}
    SecurityCheck -- 触发风控拦截 --> Block[提示请求过于频繁或人机验证失败]
    SecurityCheck -- 校验通过 --> QueryDB[(检索数据底层)]
    
    QueryDB --> MatchCheck{三要素是否完全一致?}
    MatchCheck -- 不匹配/不存在 --> EmptyResult[展示友好空状态提示:<br/>未查询到符合条件的证书信息]
    MatchCheck -- 严格匹配成功 --> LogAccess[写入核验审计日志]
    
    LogAccess --> RenderResult[渲染卡片式详情页]
    RenderResult --> SubDetails[1. 基础信息展示<br/>2. 院校与学历专业信息<br/>3. 证书编号与发证结论<br/>4. 动态防伪水印与溯源二维码]
    SubDetails --> Actions[用户操作: 返回 / 打印证明 / 扫码分享]
```

### 2.2 管理员运维与数据入库流程
```mermaid
flowchart TD
    AdminLogin([管理员安全登录]) --> TokenAuth{HttpOnly Cookie JWT 鉴权}
    TokenAuth -- 失败 --> LoginErr[拒绝访问]
    TokenAuth -- 成功 --> AdminDash[管理控制台 Dashboard]
    
    AdminDash --> BatchImport[1. 批量 Excel 数据导入]
    AdminDash --> ManualCRUD[2. 单条录入 / 修改 / 状态作废 (禁止物理删除)]
    AdminDash --> AuditLog[3. 查询与导出日志审计]
    AdminDash --> SysConfig[4. 系统标题与全局参数配置]
    
    BatchImport --> UploadXLSX[上传标准 .xlsx 文件]
    UploadXLSX --> ValidateData{格式与必填字段校验}
    ValidateData -- 校验有误 --> ErrorReport[生成错误行报告供下载]
    ValidateData -- 校验通过 --> UpsertDB[(批量事务写入数据库)]
```

---

## 3. 系统技术架构与选型

经综合技术选型对比，推荐采用 **现代化轻量全栈架构（Python FastAPI + SQLite/MySQL + 响应式前端）**。

### 3.1 总体架构分层
```mermaid
graph TB
    subgraph ClientLayer [表现层 Client Layer]
        PC[PC 浏览器]
        Mobile[移动端 H5 / 微信浏览器]
        AdminUI[响应式管理后台]
    end

    subgraph GatewayLayer [接入与安全层 Gateway & Security]
        Nginx[Nginx 反向代理 / SSL 终止]
        RateLimiter[IP 频控 / Rate Limiter]
        AppFilter[应用层安全过滤 (参数绑定 + 模板转义)]
    end

    subgraph ServiceLayer [业务与核心服务层 Core API Service]
        FastAPI[FastAPI 异步核心引擎]
        QueryService[精确核验服务]
        ImportService[Excel 解析引擎 openpyxl]
        AuthService[HttpOnly Cookie JWT 鉴权 / RBAC]
        AuditService[异步日志审计]
    end

    subgraph DataLayer [数据持久层 Persistence Layer]
        MainDB[(主数据库: SQLite / MySQL)]
        FileStore[(本地附件/证件照存储)]
    end

    ClientLayer --> GatewayLayer
    GatewayLayer --> ServiceLayer
    ServiceLayer --> DataLayer
```

### 3.2 技术栈明细
| 模块 | 推荐技术 | 选型原因 |
| :--- | :--- | :--- |
| **后端框架** | Python 3.10+ / FastAPI | 高性能异步 ASGI 架构，内置 Pydantic 严格输入校验，接口自动生成 OpenAPI 文档 |
| **ORM / 数据交互** | SQLAlchemy 2.0 + Alembic | 数据库解耦，开发阶段零配置使用 SQLite，生产环境一行配置平滑切换 MySQL/PostgreSQL |
| **前端核验页** | 原生 HTML5 + CSS3 + 现代 JS | 零打包依赖、毫秒级首屏加载、完全还原参考站视觉风格、极小资源消耗 |
| **后台管理前端** | 响应式 Admin UI (轻量现代化模板) | 适配桌面与平板，操作高效，包含数据表格、筛选搜索、模态框编辑、导入弹窗 |
| **Excel 引擎** | OpenPyXL / Pandas | 工业级 Excel 读写，支持大数据量流式导入，自动校验证件号与日期格式 |
| **部署形态** | Docker / Uvicorn + Systemd | 单机独立镜像交付，容器化一键部署与数据挂载 |

---

## 4. 界面与交互设计（对标 http://wdpxxx.wmnr.cn/）

### 4.1 查询首页规范
* **顶部导航与标识（Top Banner）**：
  * 主标题：系统名称（例如：`全国高等教育学历证书查询系统` 或 `技能人才评价证书全国查询系统`）
  * 副标题：英文对应标识（如 `National Inquiry System for Skilled Talent Evaluation Certificates`）
  * 下方贯穿一条深蓝（`#003366`）主基调分隔线，奠定权威严谨氛围。
* **搜索卡片区域（Search Box）**：
  * 背景微灰居中卡片（`#ECEFF0`），四周留白，适配各类屏幕居中。
  * **三项必填输入框**：
    1. **姓　　名**：占位提示“请输入你的姓名”，去除前后空格。
    2. **证件号码**：占位提示“请输入你的证件号码”（支持 18 位身份证或护照格式校验）。
    3. **证书编号**：占位提示“请输入你的证书编号”。
  * **提交按钮**：醒目深蓝/科技蓝按钮（`#2F90C5`），hover 时微动效。
  * **提示备注**：`注：请输入姓名、证件号码和证书编号即可查询。`

### 4.2 查询结果页规范
* **标题区**：醒目居中大标题 `证书查询结果` / `学历查询结果`，附带科技蓝渐变下划线。
* **信息展示卡片（Info Card）**：
  * 采用白色圆角卡片（`border-radius: 8px`，微微投影 `box-shadow`）。
  * 顶部带有卡片 Header：左侧蓝色装饰块 + 标题文字 `基本信息与学历详情`。
  * **内容布局（对标原站特色：一排双列流式）**：
    * 桌面端（PC）：采用 2 列 Grid 布局（Label 固定宽 100px，Value 自动延伸换行）。
    * 移动端（Mobile）：自适应调整间距与字体大小，保持整洁清晰排版。
* **字段展示清单**：
  1. **姓名**：张三
  2. **性别**：男 / 女
  3. **出生日期**：1998年05月20日
  4. **证件号码**：`110101********1234`（前6位、后4位明文，中间8位脱敏）
  5. **院校名称 / 评定机构**：XX工程技术大学 / XX职业评价中心
  6. **专业名称**：计算机应用技术 / 机械制造
  7. **学历层次 / 技能等级**：专科 / 本科 / 三级(高级工)
  8. **学习形式**：普通全日制 / 成人脱产 / 网络教育
  9. **证书编号**：`G20231102987654`（高亮加粗）
  10. **入学日期**：2020年09月01日
  11. **毕业/发证日期**：2024年06月30日
  12. **毕（结）业结论**：毕业 / 合格
  13. **核验状态**：有效（绿色徽标标识）
* **防伪与增值功能**：
  * **页面半透明防伪水印**：背景斜向平铺微透明文字水印（包含当前系统名称与核验时间戳）。
  * **核验溯源二维码（带签名的防篡改直通 Token）**：手机扫码可直接在移动端重现当前核验结果页。后端生成 HMAC 签名凭证（`?verify_token=xxx`），Token 仅包含证书记录 ID、签发时间与过期时间，不含姓名、证件号等个人信息，既保证三要素闭环，又避免在 URL 中暴露隐私。
    * 默认有效期 24 小时（可在系统配置修改），可重复扫码；过期后需重新走三要素查询。
    * 签名密钥通过环境变量注入，支持轮换；证书被作废（`status=0`）后，既有 Token 立即失效。
    * **产品安全提示**：该 Token 实质是“24 小时分享链接”，任何持有链接者均可在有效期内反复查看该记录（含脱敏证件号）。需在结果页明确提示用户“分享链接即授权他人查看本记录”，避免用户误以为仅用于本人验真。
  * **底部操作栏**：
    * `返回查询页` 按钮（Primary Blue）
    * `打印证明 / 导出 PDF` 按钮（可选，支持标准排版打印）

---

## 5. 数据库模型设计 (Data Schema)

### 5.1 学历证书主表 `education_records`
| 字段名 | 类型 | 约束 | 说明 |
| :--- | :--- | :--- | :--- |
| `id` | Integer | PK, AutoIncrement | 自增主键 ID |
| `name` | Varchar(64) | Not Null | 姓名（查询要素 1，在单行命中后内存比对） |
| `id_card_hash` | Varchar(64) | Not Null | 证件号码 HMAC-SHA256 哈希（查询要素 2，在单行命中后内存盲比对） |
| `id_card_enc` | Varchar(255) | Not Null | 证件号码 AES-256-GCM 密文（仅后台二次授权查看/导出时解密） |
| `certificate_no` | Varchar(64) | Not Null, Unique, Index | 证书编号（查询要素 3，全局唯一索引起始命中点） |
| `gender` | Varchar(10) | Nullable | 性别（男/女） |
| `birth_date` | String(10) | Nullable | 出生日期（标准 ISO 格式 YYYY-MM-DD） |
| `institution_name`| Varchar(128) | Not Null | 院校名称/发证机构 |
| `major` | Varchar(128) | Nullable | 专业名称/工种职业 |
| `education_level` | Varchar(32) | Nullable | 学历层次/技能等级（大专/本科/硕士等） |
| `study_type` | Varchar(32) | Nullable | 学习形式（普通全日制/成人教育等） |
| `duration_years` | Varchar(16) | Nullable | 学制年限（预留字段，如“3年”、“4年”） |
| `examining_body` | Varchar(128) | Nullable | 主考/评定机构（预留扩展字段） |
| `admission_date` | String(10) | Nullable | 入学日期（标准 ISO 格式 YYYY-MM-DD） |
| `graduation_date` | String(10) | Nullable | 毕业日期/发证日期（标准 ISO 格式 YYYY-MM-DD） |
| `conclusion` | Varchar(32) | Nullable | 毕（结）业结论（毕业/结业/合格） |
| `photo_url` | Varchar(255) | Nullable | 证书电子证件照存储路径/URL |
| `status` | SmallInt | Default 1 | 状态：1-有效，0-作废已撤销（全面软删除，严禁物理删除以保留不可篡改审计证据） |
| `remark` | Text | Nullable | 内部审核备注 |
| `created_at` | DateTime | Default Now | 录入时间 |
| `updated_at` | DateTime | Default Now | 更新时间 |

*索引设计（死索引剔除与极速查询）*：
* 仅保留 `certificate_no` 唯一索引：公众核验与二维码直通均先由 `certificate_no` 索引直接收敛定位到单行记录，姓名与 `id_card_hash` 均由应用层内存常量时间比对（`hmac.compare_digest`），因此 `name` 与 `id_card_hash` 上的单列或复合索引均为无用的死索引，已予以剔除，同时提升高频批量导入的写入性能。
* 生产环境若存在并发写入（批量导入），SQLite 需开启 WAL 模式（`PRAGMA journal_mode=WAL`）缓解读写互斥；若写入与查询均高频，直接切换 MySQL 以避免单写者锁阻塞 P95 响应目标。

### 5.2 系统管理员表 `admin_users`
| 字段名 | 类型 | 约束 | 说明 |
| :--- | :--- | :--- | :--- |
| `id` | Integer | PK, AutoIncrement | 主键 ID |
| `username` | Varchar(64) | Unique, Not Null | 管理员用户名 |
| `password_hash` | Varchar(255) | Not Null | Argon2id (默认推荐) / Bcrypt (兼容后备) 加密哈希密码 |
| `role` | Varchar(32) | Default 'admin' | 角色（super_admin / admin / operator） |
| `is_active` | Boolean | Default True | 是否启用 |
| `failed_attempts` | Integer | Default 0 | 连续登录失败次数计数器 |
| `locked_until` | DateTime | Nullable | 账号临时锁定截止时间 |
| `last_login_at` | DateTime | Nullable | 最后登录时间 |

### 5.3 核验与操作审计日志表 `query_logs`
| 字段名 | 类型 | 说明 |
| :--- | :--- | :--- |
| `id` | BigInt | 自增主键 |
| `log_type` | Varchar(32) | 日志类型：'public_query'（公众查验）/ 'admin_export'（管理员导出敏感数据） |
| `query_name_mask` | Varchar(64) | 查询输入的姓名（脱敏，如“张*”）或操作管理员用户名 |
| `query_id_card_mask`| Varchar(32) | 查询证件号（脱敏记录，符合个保法） |
| `query_cert_no` | Varchar(64) | 查询输入的证书编号或导出批次说明 |
| `is_matched` | Boolean | 是否命中匹配到有效证书 |
| `export_count` | Integer | 若为导出日志，记录导出的敏感数据总条数 |
| `client_ip` | Varchar(64) | 请求客户端真实 IP |
| `user_agent` | Varchar(255)| 客户端请求 User-Agent |
| `created_at` | DateTime | 查询/操作时间戳 |

*脱敏与二次授权补充*：
* `query_cert_no` 若经评估亦属敏感凭证（部分业务场景视证书编号为身份凭证），应按编号规则做部分脱敏（保留首尾若干位）后再落库；是否脱敏需在评审会确认。
* **Excel 导出高危防护**：后台导出含明文身份证的操作必须经由具备超管权限的管理员二次密码确认，并在 `query_logs` 中记录专属审计日志（操作人、时间、导出记录条数、导出原因），严防内鬼批量拖库。

### 5.4 系统配置表 `system_configs`
存储可动态维护的系统参数：
* `system_title`：系统名称（如：技能人才评价证书全国查询系统）
* `system_subtitle`：副标题/英文名
* `footer_text`：底部版权与咨询电话
* `query_notice`：查询须知提示文字
* `rate_limit_per_minute`：单 IP 访问频率上限阈值
* *实现注意*：以上动态参数由进程内缓存读取（启动加载 + 变更后失效刷新），避免每次请求查库引入额外延迟；`rate_limit_per_minute` 变更需同步刷新限流器令牌桶配置。

---

## 6. 系统安全性与漏洞深度防御设计 (OWASP Top 10 & 数据合规体系)

学历与证书查询系统直接涉及公众敏感身份信息与官方凭据真伪，属于极易遭受撞库、批量爬取、钓鱼镜像与注入攻击的高风险应用。本系统在设计层面构建**多层纵深防御体系（Defense-in-Depth）**，全面覆盖 OWASP Top 10 漏洞防护：

```mermaid
graph TD
    subgraph NetSec [1. 网络与接入层防御]
        DDoS[Nginx IP 频控 / 流量整形]
        BotDefense[动态滑块验证码 / 爬虫人机拦截]
        Headers[安全响应标头 CSP / HSTS / X-Frame-Options]
    end

    subgraph AppSec [2. 应用层与业务逻辑防御]
        UniformResp[统一错误返回 / 时序一致性对比]
        SchemaVal[Pydantic 严格类型白名单校验]
        XSS_CSRF[模板自动转义 + 双重 Cookie CSRF 防御]
        FileCheck[Excel 炸弹防御 + 图片 Pillow 重绘剥离木马]
    end

    subgraph DataSec [3. 数据与密码学防护]
        HMACBlind[HMAC-SHA256 盲比对 / AES-256-GCM 加密落库]
        Argon2Pass[Argon2id / Bcrypt 强哈希密码]
        LogMask[审计日志脱敏存储与 180 天生命周期]
    end

    NetSec --> AppSec
    AppSec --> DataSec
```

### 6.1 防遍历、防爬虫与防时序攻击 (Anti-Scraping & Timing Attack Defense)
1. **三要素常量时间比对（时序攻击防护）**：
   * 采用 `hmac.compare_digest()` 实施安全常量时间比对，严禁使用逐步退出（Early-Return）逻辑，确保攻击者无法通过微秒级网络时延差异推断“证书编号是否存在”或“哪一项要素匹配成功”。
   * **空结果路径盲化（Dummy Compare）**：由于“先按证书编号唯一索引查询”在无此编号时直接返回空、耗时更短，会泄露“证书编号是否存在”。因此当 DB 未命中时，仍需对一组固定假数据执行完全相同的 HMAC 计算与常量时间比对，使命中 / 未命中的整体耗时路径一致。
2. **全统一错误反馈（信息盲化）**：
   * 无论因“无此证书”、“姓名不符”、“身份证号不匹配”或“格式不合规”，系统对外一律返回统一提示：`“未查询到符合条件的证书信息，请检查查询条件后重试”`，绝不向攻击者透露具体不匹配字段。
3. **分级限流与动态熔断（Rate Limiting & Dynamic Captcha）**：
   * **L1 令牌桶限流**：单 IP 每分钟最多发起 20 次查询请求，超出则直接返回 `429 Too Many Requests`。
   * **L2 失败计数熔断**：**失败计数判定口径明确**——凡触发“三要素核验不匹配（查无此证）”或“参数白名单格式校验失败”，均计为 1 次失败。单 IP 连续失败达到 3 次，系统立即强制弹出人机滑块/图形验证码；若连续失败达 10 次，触发临时封禁（该 IP 拦截 15 分钟），阻断全自动批量碰撞工具。
   * **真实 IP 信任链**：限流、封禁与审计均依赖真实客户端 IP。Nginx 需配置 `proxy_set_header X-Real-IP $remote_addr;` 等正确透传，且应用层**仅信任来自本机 Nginx 回环地址的 `X-Forwarded-For`**，否则攻击者可伪造该头绕过频控与封禁。

### 6.2 注入类漏洞防护 (SQLi & SSTI)
1. **全链路参数化查询（ORM Parameter Binding）**：
   * 系统采用标准关系型数据库（SQLite/MySQL），无 NoSQL 场景。核心业务严禁拼接原始 SQL 语句，所有数据交互严格经由 SQLAlchemy 2.0 ORM 参数绑定执行，从根源消除 SQL 注入（SQLi）隐患。
2. **Pydantic 严格输入白名单清洗与服务端模板防注入 (SSTI 防护)**：
   * `name`：限制长度 1~50 字符，正则白名单校验（仅允许中文汉字、少数民族间隔符 `·`、标准英文字符），过滤特殊控制符与 SQL/HTML 关键字。
   * `id_card`：自动去除前后空格，严格校验 18 位身份证校验码规则或护照格式，长度限制 1~30 字符。
   * `certificate_no`：仅允许字母、数字及下划线短横线，长度限制 6~64 字符，非法格式直接在进入数据库前拒止。

### 6.3 跨站脚本 (XSS) 与点击劫持 (Clickjacking) 防护
1. **模板输出强制转义**：
   * 前端渲染引擎（Jinja2）全局强制开启 `autoescape=True`，所有后端输出至 HTML 页面的动态文本均自动执行 HTML Entity 实体转义。
2. **严格的 HTTP 安全响应标头 (Security Headers)**：
   * `X-Frame-Options: DENY`：**严格禁止第三方页面通过 iframe 嵌套本系统**，彻底杜绝冒用官方背书实施“点击劫持”或高仿假冒钓鱼。
   * `Content-Security-Policy (CSP)`：`default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:;`，严格限制外部恶意脚本加载。
   * `X-Content-Type-Options: nosniff`：防止浏览器嗅探并执行伪装成文本的恶意可执行文件。
   * `Referrer-Policy: strict-origin-when-cross-origin`：防止向第三方外链泄露查询参数。

### 6.4 跨站请求伪造 (CSRF) 与会话认证安全
1. **管理后台 Cookie 安全基线**：
   * 管理员认证 Token 统一采用 **JWT 存储于 Cookie** 中，并强制启用 `HttpOnly; Secure; SameSite=Strict` 标头（绝不存放在 localStorage 中），完全切断前端 JavaScript 读取 Cookie 的途径（防 XSS 盗取 Token）。
2. **CSRF 双重防护机制**：
   * 依赖 `SameSite=Strict` 阻断绝大部分跨站请求；后台高危接口（POST / PUT）辅以 CSRF Token 校验，防范钓鱼网站诱导管理员触发非自愿操作。
3. **密码哈希规范与暴力破解防护**：
   * 密码哈希采用现代抗 GPU 破解的 **Argon2id** 算法（标准推荐参数：内存开销 `memory_cost=65536` 即 64MB，迭代轮数 `time_cost=3`，并行线程数 `parallelism=4`）；保留 **Bcrypt (Cost=12)** 作为后备兼容，彻底淘汰简易 MD5 与明文。
   * 后台登录接口加入防爆破计数器：15 分钟内连续输错密码 5 次，该管理员账号自动锁定 30 分钟，并记录安全告警日志。

### 6.5 文件上传漏洞与 Excel 炸弹防御 (File Upload & Decompression Bomb)
1. **Excel 批量导入安全加固**：
   * **文件类型与大小硬限制**：仅允许标准 `.xlsx` 格式，文件大小上限为 10MB；单次导入行数上限为 5,000 行。
   * **防 XML 实体注入 (XXE) 与解析炸弹**：使用 `openpyxl` 安全读取模式，关闭外部 DTD 实体解析与宏脚本运行权限（严禁 `.xlsm` 上传）。
   * **内存安全**：采用逐行迭代（read_only=True / iter_rows）流式读取，杜绝一次性将恶意构造的解压膨胀文件载入内存造成服务器 OOM 崩溃。
2. **证书证件照上传安全处理**：
   * **文件头幻数（Magic Bytes）校验**：不仅校验扩展名，更通过文件头二进制字节码校验真实 MIME 类型（仅放行 `image/jpeg`、`image/png`）。
   * **Pillow 二次重绘与剥离 EXIF**：服务端对上传的照片统一调用图像库进行重采样压缩并重新编码另存，彻底清除图片中隐藏的 PHP/Webshell 恶意后门与 GPS 等用户隐私元数据。
   * **静态存储目录无执行权限**：Nginx 配置静态图片目录关闭 PHP/Python/CGI 脚本执行权限，即便文件意外被恶意覆盖也无法被解析执行。

### 6.6 敏感数据生命周期与存储加密 (PII Security)
1. **双列脱敏与密文存储**：
   * `id_card_hash`：采用基于独立私密密钥的 HMAC-SHA256 算法生成盲哈希，仅用于数据库索引等值匹配，无法反向逆推出身份证原文。
   * `id_card_enc`：采用工业级 AES-256-GCM 对称加密，密文入库；加解密密钥独立于数据库，由环境变量注入，仅在管理员后台经二次授权时方可解密展示。
   * **残余风险与密钥轮换**：身份证号信息熵较低（有效空间约 2^36），HMAC-SHA256 为快速哈希，故**若 HMAC 密钥泄露，攻击者可离线枚举全量身份证号批量还原哈希**。必须将 HMAC 密钥置于独立于数据库的高权限环境变量 / KMS 中并强制轮换；轮换时需用 `id_card_enc` 解密出原文后以新密钥重算 `id_card_hash`（离线迁移脚本，勿在请求路径内执行）。
2. **审计日志隐私脱敏**：
   * 核验日志表 `query_logs` 中绝不记录明文身份证号与完整姓名，仅保留脱敏掩码（如 `李*`、`310104********1234`），且设定 180 天自动过期分批清理任务。
3. **二维码 Token 签名防篡改**：
   * 核验二维码直通 Token 采用 HMAC 签名（包含证书唯一 ID、签发时间、随机 Nonce 与 24 小时有效时间戳），禁止携带用户明文信息；后台作废证书后，Token 立即被撤销阻断。

### 6.7 基础设施与系统隐蔽性 (Security by Obscurity & Hardening)
1. **屏蔽服务器特征与报错堆栈**：
   * 生产环境全局禁用 `DEBUG` 模式。
   * Nginx 与 Uvicorn 移除 `Server` 标头及软件版本号（如隐藏 `FastAPI/0.110.0`），500 异常统一输出无状态友好排障页，杜绝泄露代码行号、文件绝对物理路径及环境变量。
2. **阻断敏感文件与路径遍历**：
   * Web 服务端严格拦截 `.git`, `.env`, `*.db`, `*.sqlite`, `*.bak`, `*.sql` 等目录及文件的公网访问请求（直接返回 404/403）。
   * 全面启用 HTTPS，开启 HSTS 策略（`Strict-Transport-Security: max-age=31536000; includeSubDomains`）。

### 6.8 数据合规与等保定级 (Compliance)
本系统处理身份证号等**敏感个人信息**，正式上线前须完成以下合规准备，避免评审/上线被安全方否决：
1. **网络安全等级保护（等保）定级备案**：此类面向公众、处理敏感身份信息的系统通常需按**二级或三级**定级并完成备案与测评；具体等级由安全评估确认。
2. **隐私政策与单独同意**：依据《个人信息保护法》，收集身份证号等敏感信息需取得用户**单独同意**，并提供明确的隐私政策与查询须知（第 4.1 节已预留 `query_notice`）。
3. **数据存储位置与出境说明**：明确数据物理存储地域；涉及跨境传输或境外访问时，需完成相应安全评估。
4. **日志留存与删除策略**：审计日志 180 天生命周期（第 6.6 节）需与法定留存要求（如等保、司法取证）核对，避免冲突。

---

## 7. 部署与运维策略

### 7.1 单机极简部署与可靠备份策略
* 运行依赖仅需 Python 3.10+。
* 数据库使用本地单一 `data/education.db` 文件。
* **WAL 模式下的安全热备份（防丢数据）**：由于开启了 SQLite WAL 模式，已提交事务可能暂存在 `-wal` 和 `-shm` 文件中，**直接复制单个 `.db` 文件会导致数据损坏或丢失最新提交**。正确备份方案必须执行：
  ```bash
  sqlite3 data/education.db ".backup 'data/backup_$(date +%Y%m%d_%H%M%S).db'"
  ```
  或在执行文件复制前执行 `PRAGMA wal_checkpoint(TRUNCATE)` 强制刷盘归零，并同时打包 `.db`, `.db-wal`, `.db-shm`。
* **开箱初始化 Seed 机制**：系统首次启动或执行 `python -m app.init_db` 时，自动检测并初始化数据库结构，若不存在管理员账号则自动创建初始超级管理员账号（可通过环境变量 `ADMIN_USER` / `ADMIN_PASSWORD` 指定，默认引导修改强密码）。
* 使用 Uvicorn + Systemd 作为守护进程自启动。

### 7.2 Docker 容器化方案（生产推荐）
* 提供标准 `Dockerfile` 与 `docker-compose.yml`。
* 包含服务容器与数据持久化目录映射：
  * `./data` -> 挂载数据库文件与静态上传图片
  * `./logs` -> 挂载系统与访问日志
* 前置配置 Nginx 作为反向代理并配置 HTTPS 证书。

---

## 8. 开会讨论关注点与决议事项 (Meeting Checklist)

在方案评审会议上，建议重点讨论以下几点并形成最终结论：

- [ ] **0. 业务范围（最优先）**：本系统查询的是“学历证书”还是“技能人才评价证书”（参考站实际为后者）？或两者都支持？该结论决定字段、文案与结果页内容。注意：本文第 4.2 节结果页字段为依据参考站前端结构的推测，参考站后端匹配逻辑与真实结果页字段未能核实。
- [ ] **1. 业务字段确认**：除参考站现有的字段外，已在数据表中预留了“学制年限”、“主考/评定机构”及“电子照片”字段。会议可最终拍板本次一期上线哪些展示项。
- [ ] **2. 系统名称与主题色**：系统对外展示的权威名称（例如是“技能证书全国查询”还是“高等学历/研修学历查询”？），主色调是否沿用原站的经典工信/政务蓝风格（`#003366` + `#2F90C5`）？
- [ ] **3. Excel 导入模板与覆盖策略**：默认采用以“证书编号”为唯一键的 Upsert 模式（已存在则覆盖更新，不存在则新增插入，并返回导入统计报告）。如需严格防止误覆盖，可选择“遇重复跳过报错”模式。
- [ ] **4. 部署环境与域名准备**：确认最终部署的主机配置（操作系统、是否有公网 IP、域名备案与 SSL 证书情况）。
- [ ] **5. 合规与等保**：确认是否需要等保定级备案（建议二级/三级）、隐私政策与单独同意、数据存储地域与日志留存周期要求。
- [ ] **6. 证书作废与补换证编号复用规则**：当证书被作废（`status=0`）后，若发生补证或信息更正，是否允许复用原证书编号？由于当前数据表设定了 `certificate_no` 全局唯一索引，若允许复用，需在设计上变更为“业务逻辑复合唯一 (certificate_no + status=1)”或采用“原编号_v2”版次规则。

---

## 9. 项目推进排期建议 (4周交付计划，仅为初步估算，待评审后按人力与范围重新评估)

| 阶段 | 周期 | 核心工作内容 | 交付成果物 |
| :--- | :--- | :--- | :--- |
| **第一阶段：需求冻结与框架搭建** | 第 1 周 | 确认数据字典、初始化 FastAPI 核心工程、建立 SQLite/MySQL 模型迁移脚本 | 基础脚手架代码与数据库表结构 |
| **第二阶段：前台核验与视觉还原** | 第 2 周 | 1:1 精确复刻参考站查询首页与卡片结果页、自适应测试、三要素匹配逻辑 | 公众端完整查询与展示页面 |
| **第三阶段：后台管理与 Excel 导入** | 第 3 周 | 开发管理员后台、集成 openpyxl 实现模板下载与批量导入导出、增删改查 | 完整管理控制台功能 |
| **第四阶段：安全加固与部署上线** | 第 4 周 | 接入防刷限流、防伪水印、二维码生成、Docker 打包测试、上线试运行 | 生产镜像、部署手册与使用说明书 |
