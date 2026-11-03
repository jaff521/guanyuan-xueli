# 学历与证书全国核验查询系统 (National Certificate Inquiry & Verification System)

对标技能人才评价证书全国查询系统（`http://wdpxxx.wmnr.cn/`）的高可用、生产级、防撞库遍历与时序侧信道盲化的学历/技能证书在线核验查询系统及管理控制台。

---

## 🌟 核心特性与安全架构

### 1. 前台公众核验端
* **1:1 原生视觉与自适应交互**：采用轻量纯 HTML5/CSS3/Jinja2 模板渲染，零 Node.js 前端依赖，完美复刻原站蓝白主视觉；
* **三要素严格精准查验**：必须输入“姓名 + 证件号码 + 证书编号”三要素方可查验，杜绝任意单字段或二字段枚举；
* **时序侧信道盲化（Anti-Timing Blinding）**：仅通过 `certificate_no` 唯一索引定位单行；查无记录时自动执行 `perform_dummy_compare`，消除微秒级网络响应时延分差，从根本上阻断侧信道探测；
* **防篡改带签名 QR 直通查验**：查询结果动态生成带 HMAC-SHA256 签名的短期直通 Token 二维码，扫码即验，防伪造打印凭证；
* **动态水印与证明打印**：详情页集成半透明斜向动态防伪水印（机构名称 + 时间戳），支持一键打印官方证明。

### 2. 安全合规与纵深防御
* **敏感身份信息加密存储与盲哈希**：
  * `id_card_hash`：采用服务端 HMAC-SHA256 Pepper 盲哈希，用于内存等值比对，杜绝彩虹表碰撞；
  * `id_card_enc`：采用强密码学标准 **AES-256-GCM** 认证加密，保证数据库泄露时身份证明文不外泄；
* **OWASP 安全响应标头**：
  * 全局强推 `X-Frame-Options: DENY`（严禁 iframe 套壳钓鱼）；
  * `X-Content-Type-Options: nosniff` 与严格 `Content-Security-Policy`；
* **分级限流与真实 IP 信任链**：
  * 仅信任本地 Nginx 反向代理回环地址传来的 `X-Forwarded-For`，防止恶意客户端伪造 IP 标头绕过频控；
  * 滚动令牌桶限流（单 IP 默认 20 次/分钟），超限自动熔断封禁 15 分钟；
* **全面软删除规范**：
  * 全站严禁物理删除（DELETE），作废一律置 `status=0`，永久保留操作与防伪追溯记录。

### 3. 管理员控制台
* **安全会话认证**：管理员 JWT 凭据严格存储于 `HttpOnly; Secure; SameSite=Strict` Cookie 中，彻底防御 XSS 窃取；
* **防爆破账户锁定**：密码采用 **Argon2id**（64MB内存，3迭代，4线程）抗 GPU 破解；连续 5 次输错密码自动锁定账号 30 分钟；
* **流式 Excel 批量导入与 Upsert 冲突合并**：支持 5000 行级流式模板导入，以“证书编号”为唯一业务键自动实现覆盖更新（Upsert），并支持开箱下载标准导入模板。

---

## 🚀 极速启动与运行指南

### 方式一：本地虚拟环境运行（Python 3.9+）

1. **克隆项目并进入目录**：
   ```bash
   git clone <repo-url>
   cd guanyuan-xueli
   ```

2. **创建并激活虚拟环境**：
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

3. **启动应用服务（首次启动自动创建表结构与初始超管账号）**：
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```

4. **访问系统**：
   * 前台公众查验：`http://127.0.0.1:8000/`
   * 后台管理登录：`http://127.0.0.1:8000/admin/login`
     * 默认账号：`admin`
     * 默认密码：`Admin@2026!ChangeMe`（登录后建议立即在环境变量中修改）

---

### 方式二：Docker & Docker Compose 一键容器化部署

```bash
docker compose up -d --build
```
数据将自动持久化于宿主机 `./data/` 目录。

---

## 🧪 自动化测试套件

系统严格遵循测试驱动开发（TDD），全量测试包含密码学、防时序盲化、安全标头、流式 Excel、状态软删除及全链路 E2E 测试：

```bash
.venv/bin/pytest tests/ -v
```

---

## 💾 SQLite WAL 模式安全热备份说明

本系统在底层启用了 SQLite **WAL（Write-Ahead Logging）** 模式，以支撑高并发读写。

> [!WARNING]
> **切勿直接物理复制单个 `education.db` 文件进行备份**！因为最新提交的事务可能暂存在 `education.db-wal` 缓存中，直接复制单文件会导致数据丢失或库损坏。

**标准的生产热备份命令**：
```bash
sqlite3 data/education.db ".backup 'data/backup_$(date +%Y%m%d_%H%M%S).db'"
```
或在执行文件复制前执行 `PRAGMA wal_checkpoint(TRUNCATE)` 强制刷盘归零，并同时打包 `.db`, `.db-wal`, `.db-shm` 三件套。
