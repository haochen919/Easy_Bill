# Easy_Bill 设计文档

> **版本**：v2.2  
> **日期**：2026-09-04  
> **作者**：Claude Code  

---

## 1. 项目概述

### 1.1 项目定位
**Easy_Bill** 是一款面向个人用户的本地化记账 Web 应用，旨在帮助用户记录日常收支、管理预算、分析消费习惯，支持数据的导入导出与备份恢复，并通过**月度智能财务报告**辅助用户进行财务健康管理。

### 1.2 核心特性
- **零部署成本**：纯 Django + SQLite，单进程即可运行
- **全平台访问**：响应式 Web 设计，支持桌面端与移动端
- **数据自主权**：数据存储在本地，支持 Excel 导入导出和 JSON 备份
- **可视化分析**：集成 Chart.js 提供多维度消费图表
- **智能月报**：每月自动生成财务报告，提供个性化的收支优化建议
- **邮件推送**：支持通过 SMTP 将月报推送至邮箱

---

## 2. 技术架构

### 2.1 技术栈

| 层级 | 技术选型 | 版本 | 说明 |
|------|---------|------|------|
| 后端框架 | Django | 5.1.4 | Python Web 框架 |
| 定时任务 | django-crontab | 0.6.0 | 轻量级 cron 定时任务 |
| 数据库 | SQLite | 3.x | 嵌入式关系型数据库 |
| 前端框架 | Bootstrap | 5.1.3 | UI 组件库（CDN 引入） |
| 图表库 | Chart.js | 3.x | 数据可视化（CDN 引入） |
| 图标库 | Font Awesome | 6.0.0 | 矢量图标（CDN 引入） |
| 数据处理 | pandas + openpyxl | 2.2.3 / 3.1.5 | Excel 读写支持 |
| 环境管理 | python-dotenv | - | 运行时配置 |

### 2.2 项目结构

```
Easy_Bill/
├── Easy_Bill/                 # 项目配置包
│   ├── __init__.py
│   ├── settings.py            # Django 全局配置
│   ├── urls.py                # 根路由配置
│   ├── asgi.py                # ASGI 入口
│   └── wsgi.py                # WSGI 入口
├── uibill/                    # 核心应用（账单管理）
│   ├── models.py              # 数据模型定义
│   ├── views.py               # 业务视图逻辑
│   ├── forms.py               # 表单定义
│   ├── admin.py               # Django Admin 配置
│   ├── reports.py             # 月度报告分析引擎
│   ├── cron.py                # 定时任务入口
│   ├── tests.py               # 单元测试（当前为空）
│   ├── apps.py                # 应用配置
│   ├── management/            # Django 管理命令
│   │   └── commands/
│   │       └── generate_report.py  # 手动生成报告命令
│   ├── migrations/            # 数据库迁移文件
│   └── templates/             # 应用级模板
│       ├── base.html          # 移动端导航补充
│       ├── home.html          # 首页仪表盘
│       ├── query.html         # 统计分析页
│       ├── budget_list.html   # 预算列表
│       ├── budget_form.html   # 预算表单
│       ├── import_excel.html  # Excel 导入页
│       ├── backup_restore.html# 备份恢复页
│       ├── confirm_delete.html# 删除确认页
│       ├── monthly_report_list.html    # 月报列表
│       ├── monthly_report_detail.html  # 月报详情
│       └── emails/
│           └── monthly_report.html     # 邮件 HTML 模板
├── templates/                 # 全局模板
│   └── base.html              # 基础布局模板
├── manage.py                  # Django 管理命令入口
├── requirements.txt           # Python 依赖清单
├── environment.yml            # Conda 环境配置
├── .env                       # 运行时环境变量（HOST/PORT/邮件配置）
├── DESIGN_DOC.md              # 本设计文档
└── import_old_data.py         # 历史数据迁移脚本
```

### 2.3 架构模式

采用 **Django MTV（Model-Template-View）** 模式：

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Client    │────▶│   Django    │────▶│   SQLite    │
│  (Browser)  │◀────│   Server    │◀────│  (db.sqlite3)│
└─────────────┘     └─────────────┘     └─────────────┘
       │                   │
       ▼                   ▼
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│ Bootstrap 5 │     │  Chart.js   │     │ django-crontab│
│  (CDN CSS)  │     │  (CDN JS)   │     │  (定时任务)   │
└─────────────┘     └─────────────┘     └─────────────┘
```

---

## 3. 数据模型设计

### 3.1 实体关系图（ERD）

```
┌─────────────────────┐         ┌─────────────────────┐
│    Transaction      │         │      Budget         │
├─────────────────────┤         ├─────────────────────┤
│ PK id (BigAuto)     │         │ PK id (BigAuto)     │
│    transaction_date │         │    category_code    │◄──┐
│    amount (Decimal) │         │    amount (Decimal) │   │
│    category_code    │◄────────┤    period           │   │
│    description      │         │    start_date       │   │
│    payment_method   │         │    end_date         │   │
│    order_number     │         │    created_at       │   │
│    tags             │         │    updated_at       │   │
│    location         │         └─────────────────────┘   │
│    is_recurring     │                                    │
│    notes            │         ┌─────────────────────┐   │
│    created_at       │         │   MonthlyReport     │   │
│    updated_at       │         ├─────────────────────┤   │
└─────────────────────┘         │ PK id (BigAuto)     │   │
                                │    year_month       │   │
                                │    report_data      │   │
                                │    created_at       │   │
                                │    email_sent       │   │
                                │    email_sent_at    │   │
                                └─────────────────────┘   │
                                ┌─────────────────────┐   │
                                │   CATEGORY_CHOICES  │   │
                                ├─────────────────────┤   │
                                │ A: 生活             │───┘
                                │ B: 聚餐             │
                                │ C: 烟酒             │
                                │ D: 用品             │
                                │ E: 穿搭             │
                                │ F: 房租             │
                                │ G: 水费             │
                                │ H: 电费             │
                                │ I: 网费             │
                                │ J: 出行             │
                                │ K: 投资             │
                                │ L: 收入             │
                                │ M: 娱乐             │
                                └─────────────────────┘
```

### 3.2 模型详情

#### Transaction（交易记录）

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| `transaction_date` | DateField | 必填 | 交易发生日期 |
| `amount` | DecimalField(10,2) | 必填 | 交易金额 |
| `category_code` | CharField(1) | 必填，Choices | 消费类别代码 |
| `description` | CharField(200) | 必填 | 交易描述 |
| `payment_method` | CharField(3) | 必填，Choices | 支付方式代码 |
| `order_number` | CharField(100) | 可选 | 订单/流水号 |
| `tags` | CharField(200) | 可选 | 标签（逗号分隔） |
| `location` | CharField(200) | 可选 | 消费地点 |
| `is_recurring` | BooleanField | 默认 False | 是否为周期性支出 |
| `notes` | TextField | 可选 | 详细备注 |
| `created_at` | DateTimeField | auto_now_add | 创建时间 |
| `updated_at` | DateTimeField | auto_now | 更新时间 |

**Meta 配置**：按 `transaction_date` 和 `created_at` 降序排列。

**属性方法**：
- `is_income`：判断是否为收入（category_code == 'L'）
- `is_expense`：判断是否为支出

#### Budget（预算）

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| `category_code` | CharField(1) | 必填，引用 Transaction Choices | 预算类别 |
| `amount` | DecimalField(10,2) | 必填 | 预算金额 |
| `period` | CharField(10) | Choices: monthly/yearly | 预算周期 |
| `start_date` | DateField | 必填 | 预算开始日期 |
| `end_date` | DateField | 可选 | 预算结束日期 |
| `created_at` | DateTimeField | auto_now_add | 创建时间 |
| `updated_at` | DateTimeField | auto_now | 更新时间 |

**业务方法**：
- `get_spent_amount()`：计算预算周期内该类别的实际支出
- `get_remaining_amount()`：计算剩余预算
- `get_percentage_used()`：计算预算使用百分比

#### MonthlyReport（月度报告）

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| `year_month` | CharField(7) | unique | 年月标识，如 "2026-07" |
| `report_data` | JSONField | default=dict | 完整报告数据（汇总、类别、预算、建议、图表） |
| `created_at` | DateTimeField | auto_now_add | 创建时间 |
| `email_sent` | BooleanField | 默认 False | 邮件是否已发送 |
| `email_sent_at` | DateTimeField | null=True | 邮件发送时间 |

---

## 4. 业务逻辑设计

### 4.1 功能模块划分

```
Easy_Bill
├── ① 记账模块（核心）
│   ├── 单笔录入（支持 AJAX 无刷新提交）
│   ├── 快捷记账（基于 localStorage 的常用交易模板）
│   └── 批量导入（Excel 文件上传）
│
├── ② 查询统计模块
│   ├── 多维度筛选（日期/类别/支付方式/金额/关键词）
│   ├── 排序切换（日期/金额 正逆序）
│   ├── 图表分析（类别饼图、月度趋势、支付方式柱状图）
│   └── Excel 导出（带格式优化）
│
├── ③ 预算管理模块
│   ├── 预算设置（按类别、周期）
│   ├── 预算执行跟踪（已用/剩余/百分比）
│   └── 进度可视化（进度条 + 颜色预警）
│
├── ④ 月度报告模块（新增）
│   ├── 自动生成（Linux 服务器每月1号 django-crontab 定时任务）
│   ├── 懒生成后备（Windows 场景：打开首页时自动检测并补齐缺失报告）
│   ├── 手动生成（Web 页面按钮 或 Django manage 命令，支持指定年月）
│   ├── 智能分析引擎（收支汇总、环比趋势、预算执行、健康阈值评估）
│   ├── 个性化建议（增加投入 / 控制支出 / 良好习惯）
│   ├── 可视化图表（类别分布饼图、预算执行柱状图）
│   └── 邮件推送（HTML 邮件，含摘要和详情链接）
│
├── ⑤ 数据管理模块
│   ├── JSON 备份（全量数据导出）
│   ├── JSON 恢复（支持覆盖/追加模式）
│   └── Excel 模板下载（标准化导入格式）
│
└── ⑥ 系统模块
    ├── Django Admin 后台管理
    ├── 消息通知（操作成功/失败提示）
    └── 环境配置（.env 管理 HOST/PORT/SMTP）
```

### 4.2 路由设计

| URL 路径 | 视图函数 | 名称 | 功能 |
|---------|---------|------|------|
| `/` | `home` | home | 首页仪表盘 |
| `/add/` | `add_transaction` | add_transaction | 添加交易 |
| `/success/` | `success_view` | success | 成功提示（iframe 场景） |
| `/import/` | `import_excel` | import_excel | Excel 批量导入 |
| `/download-template/` | `download_template` | download_template | 下载导入模板 |
| `/query/` | `query_transactions` | query_transactions | 查询统计 |
| `/export/` | `export_transactions` | export_transactions | Excel 导出 |
| `/budgets/` | `budget_list` | budget_list | 预算列表 |
| `/budgets/add/` | `add_budget` | add_budget | 添加预算 |
| `/budgets/<pk>/edit/` | `edit_budget` | edit_budget | 编辑预算 |
| `/budgets/<pk>/delete/` | `delete_budget` | delete_budget | 删除预算 |
| `/reports/` | `monthly_report_list` | report_list | 月度报告列表 |
| `/reports/generate/` | `generate_report_view` | generate_report | 手动生成上月报告 |
| `/reports/<year>/<month>/` | `monthly_report_detail` | report_detail | 月度报告详情 |
| `/reports/<year>/<month>/send-email/` | `send_report_email_view` | send_report_email | 手动发送报告邮件 |
| `/backup-restore/` | `backup_restore` | backup_restore | 备份恢复页面 |
| `/backup-data/` | `backup_data` | backup_data | 执行备份 |
| `/restore-data/` | `restore_data` | restore_data | 执行恢复 |
| `/admin/` | admin.site.urls | - | Django 管理后台 |

### 4.3 报告分析引擎设计

#### 核心流程

```
输入：year, month
    │
    ├── 获取月份日期范围 ──▶ 查询该月所有 Transaction
    ├── 计算汇总指标 ─────▶ 总收入 / 总支出 / 结余 / 笔数
    ├── 计算环比数据 ─────▶ 上月同期对比（变化率）
    ├── 类别明细统计 ─────▶ 各支出类别金额、占比、环比趋势
    ├── 预算执行分析 ─────▶ 预算 vs 实际、使用率、状态分级
    ├── 智能建议生成 ─────▶ 基于健康阈值的 increase / decrease / good_habits
    └── 组装图表数据 ─────▶ Chart.js 可用的 JSON 结构
                │
                ▼
    输出：MonthlyReport 实例（持久化到数据库）
```

#### 健康阈值配置

| 类别 | 代码 | 类型 | 阈值（占收入比） |
|------|------|------|----------------|
| 房租 | F | 固定支出 | ≤ 30% |
| 生活 | A | 必要支出 | ≤ 20% |
| 聚餐 | B | 必要支出 | ≤ 20% |
| 烟酒 | C | 可选消费 | ≤ 10% |
| 用品 | D | 必要支出 | ≤ 10% |
| 穿搭 | E | 可选消费 | ≤ 10% |
| 水费 | G | 固定支出 | ≤ 5% |
| 电费 | H | 固定支出 | ≤ 5% |
| 网费 | I | 固定支出 | ≤ 5% |
| 出行 | J | 必要支出 | ≤ 15% |
| 投资 | K | 成长类 | ≥ 10% |
| 娱乐 | M | 可选消费 | ≤ 10% |

#### 建议生成规则

- **增加投入（increase）**：
  - 投资/成长类支出低于健康阈值（如投资占收入 < 10%）
  - 必要支出类预算使用率 < 50%（可能遗漏记录或确实需要增加投入）

- **控制支出（decrease）**：
  - 某类别支出超过预算（超支）
  - 某类别占收入比超过健康阈值（如娱乐 > 20%）
  - 某类别环比异常增长 > 50% 且金额 > 500（排除固定支出）

- **良好习惯（good_habits）**：
  - 预算内且环比下降的类别

---

## 5. 前端设计

### 5.1 布局体系

采用 **单页应用风格的多页面架构**：

- **基础布局** (`templates/base.html`)：
  - 响应式容器（最大宽度 1000px）
  - Bootstrap 5 + 自定义 CSS 变量主题
  - CDN 引入所有外部依赖（无本地静态文件）
  - 移动端底部固定导航栏（5 入口：首页 / 记账 / 统计 / 预算 / 月报）

- **页面级模板**：继承 base.html，填充 `title`、`page_title`、`header_actions`、`content`、`extra_js` 等区块。

### 5.2 响应式策略

| 断点 | 布局调整 |
|------|---------|
| ≥768px (桌面端) | 标准卡片布局、完整表格展示、无底部导航 |
| <768px (移动端) | 减少容器 padding、表格横向滚动、显示底部固定导航 |

### 5.3 图表设计

| 图表 | 类型 | 维度 | 说明 |
|------|------|------|------|
| 类别分布 | Doughnut（环形图） | 金额占比 | 排除收入类别，按金额排序 |
| 月度趋势 | Line（面积折线图） | 时间序列 | 30天内按日聚合，超30天按月聚合 |
| 支付方式 | Bar（柱状图） | 金额对比 | 排除收入类别，按金额排序 |
| 预算执行 | Bar（分组柱状图） | 预算 vs 实际 | 月度报告详情页展示 |

### 5.4 交互设计

- **AJAX 表单提交**：首页记账采用 `fetch` API 异步提交，避免页面跳转。
- **浮动消息**：自定义动画（floatUp），操作成功后 1.5s 自动消失。
- **快捷记账编辑**：从最近交易记录中自动提取前 5 条生成本地快捷模板。
- **模态框保持**："提交并继续"模式保留模态框开启状态，仅清空部分字段。

---

## 6. 安全与部署

### 6.1 当前安全配置

| 配置项 | 当前值 | 评估 |
|--------|--------|------|
| `SECRET_KEY` | 硬编码于 settings.py | ⚠️ 开发环境可接受，生产必须改为环境变量 |
| `DEBUG` | `True` | ⚠️ 生产必须设为 `False` |
| `ALLOWED_HOSTS` | `['*']` | ⚠️ 生产必须限制具体域名/IP |
| CSRF 保护 | 已启用 | ✅ 安全 |
| XSS 防护 | Django 模板自动转义 | ✅ 安全 |
| SQL 注入防护 | Django ORM 参数化查询 | ✅ 安全 |

### 6.2 部署方式

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 数据库迁移
python manage.py migrate

# 3. 创建管理员
python manage.py createsuperuser

# 4. 配置环境变量（.env 文件）
# HOST=127.0.0.1
# PORT=19011
# EMAIL_HOST=smtp.qq.com
# EMAIL_PORT=587
# EMAIL_HOST_USER=your_email@qq.com
# EMAIL_HOST_PASSWORD=your_auth_code
# REPORT_EMAIL_TO=your_email@qq.com

# 5. 启动服务
python manage.py runserver

# 6. （Linux/Mac 24小时部署）安装定时任务
python manage.py crontab add
python manage.py crontab show
```

**双场景部署说明**：

| 场景 | 运行机制 | 操作 |
|------|---------|------|
| Windows / 手动打开 | 懒生成：每次访问首页自动检测缺失的上月报告并生成 | 无需额外配置，直接运行即可 |
| Linux / 24小时在线 | 定时任务：每月1号 00:01 自动生成并邮件推送 | 执行 `python manage.py crontab add` |

---

## 7. 已修复问题记录

### 7.1 代码缺陷修复（v2.0）

| 问题 | 状态 | 修复方式 |
|------|------|---------|
| `views.py` 缺失导入（reverse, get_object_or_404, timezone, Budget, BudgetForm） | ✅ 已修复 | 补充完整导入语句 |
| `views.py` 中 `download_template` 重复定义 | ✅ 已修复 | 删除旧版简易模板，保留带说明页的完整版本 |
| `manage.py` 中 `load_dotenv()` 仅在 runserver 时调用 | ✅ 已修复 | 移到 `main()` 入口统一加载 |
| 时区配置错误（TIME_ZONE='UTC'） | ✅ 已修复 | 改为 `Asia/Shanghai`，LANGUAGE_CODE 改为 `zh-hans` |
| 模板中使用不存在的 `\|div`、`\|mul`、`\|abs` 过滤器 | ✅ 已修复 | 计算逻辑前移至视图层，模板仅做展示 |
| `Decimal` 与 `float` 混用导致类型错误 | ✅ 已修复 | reports.py 中统一将 ORM 聚合结果转为 float |

### 7.2 月度报告生成与邮件推送修复（v2.1 → v2.2）

| 问题 | 状态 | 修复方式 |
|------|------|---------|
| `django-crontab` 在 Windows 上无法运行，导致月度报告从未生成 | ✅ 已修复 | 保留 `CRONJOBS` 配置以支持未来 Linux 部署，同时新增"懒生成"机制作为 Windows 场景的后备 |
| 应用非 24 小时在线，定时任务在运行空窗期无法触发 | ✅ 已修复 | 在 `home()` 视图中增加 `_auto_generate_missing_report()`，每次打开首页自动检测并补齐缺失报告 |
| 没有手动生成报告的 Web UI 入口 | ✅ 已修复 | 新增 `generate_report_view` 视图与 `/reports/generate/` 路由，报告列表页添加"生成上月报告"按钮 |
| 没有手动发送邮件的 Web UI 入口 | ✅ 已修复 | 新增 `send_report_email_view` 视图与 `/reports/<year>/<month>/send-email/` 路由，详情页未发送时显示"发送邮件"按钮 |
| 定时任务日志路径为 Linux 硬编码 `/tmp/easy_bill_cron.log` | ✅ 已优化 | 改为 `BASE_DIR / "cron.log"`，跨平台兼容 |

---

## 8. 功能建议与演进路线

### 8.1 短期改进（1-2 周）

#### P0 - 稳定性优化
- [ ] **编写单元测试**：为 `reports.py` 的分析引擎编写测试用例（不同收支场景、边界条件）
- [ ] **异常处理增强**：`generate_monthly_report` 中增加对零收入、零支出的边界处理
- [ ] **邮件发送容错**：SMTP 连接失败时增加重试机制和降级策略（如本地日志记录）

#### P1 - 代码质量
- [ ] **提取日期筛选逻辑**：`query_transactions` 与 `export_transactions` 中有约 50 行重复的日期筛选代码，应提取为独立函数或 QuerySet 扩展
- [ ] **解决 N+1 查询**：`budget_list` 视图循环调用 `get_spent_amount()`，每条预算触发一次数据库查询，应使用 `annotate` + `Subquery` 或预计算优化
- [ ] **为 query_transactions 添加分页**：Django Paginator，默认每页 50 条
- [ ] **清理 `import_old_data.py`**：硬编码的数据库路径与实际备份文件名不匹配

#### P2 - 基础安全
- [ ] **将 `SECRET_KEY` 移入环境变量**
- [ ] **生产环境关闭 `DEBUG`**，限制 `ALLOWED_HOSTS`**
- [ ] **添加请求频率限制**（django-ratelimit），防止暴力破解或爬虫

### 8.2 中期功能（1-2 月）

#### 用户与权限体系
- [ ] 引入 Django 内置用户认证（注册/登录/登出）
- [ ] 所有数据模型添加 `user` 外键，实现多用户数据隔离
- [ ] `MonthlyReport` 添加 `user` 外键，支持多用户独立月报
- [ ] 可选：家庭成员子账户（一个主账户管理多个子账户）

#### 数据增强
- [ ] **周期性交易自动记账**：基于 `is_recurring` 字段，定时任务每月自动生成固定支出记录（房租、工资等）
- [ ] **附件上传**：支持上传发票、小票图片（使用 `ImageField` + 本地存储）
- [ ] **多币种支持**：增加货币字段和汇率换算

#### 分析增强
- [ ] **年度对比分析**：今年 vs 去年同期消费对比
- [ ] **消费异常预警**：某类别支出超过历史同期平均值 150% 时触发警告
- [ ] **预算实时预警**：预算使用达到 80% / 100% 时，在首页显示醒目的警告横幅
- [ ] **储蓄目标追踪**：设定年度储蓄目标，首页显示进度条

### 8.3 长期演进（3-6 月）

#### 架构升级
- [ ] **前后端分离**：Django 作为纯 API 后端（Django REST Framework），前端迁移至 Vue 3 / React
- [ ] **数据库升级**：SQLite → PostgreSQL，支持更复杂的统计查询和并发访问
- [ ] **容器化部署**：提供 Dockerfile 和 docker-compose.yml，支持一键部署
- [ ] **异步任务队列**：引入 Celery + Redis，替代 django-crontab，支持更复杂的定时任务和重试机制

#### 智能化功能
- [ ] **AI 自动分类**：根据描述文字自动推荐消费类别（基于规则引擎或轻量级 ML 模型）
- [ ] **智能预算建议**：根据历史消费数据，自动为各类别生成下月预算建议
- [ ] **自然语言记账**：输入"今天午餐花了35块"自动解析为结构化记录
- [ ] **消费预测**：基于历史数据预测下月各品类支出趋势

#### 生态集成
- [ ] **微信/支付宝账单自动导入**：解析微信/支付宝导出的 CSV 账单文件
- [ ] **数据同步**：支持 WebDAV / 坚果云同步，实现多设备数据共享
- [ ] **移动端 App**：使用 Tauri / Flutter 打包为桌面/移动端原生应用

### 8.4 用户体验优化建议

| 优化点 | 具体建议 | 优先级 |
|--------|---------|--------|
| 首页加载 | 统计卡片和最近记录改用 AJAX 异步加载，提升首屏速度 | P1 |
| 表单体验 | 金额输入框自动聚焦、Enter 键快捷提交、类别选择增加图标 | P1 |
| 数据展示 | 交易列表增加"今日"/"昨日"分组标签，提升可读性 | P2 |
| 图表交互 | 图表支持点击下钻（点击饼图某类别 → 筛选该类别明细） | P2 |
| 深色模式 | 增加 CSS 变量切换，支持系统级深色模式适配 | P2 |
| 键盘快捷键 | `Ctrl+N` 打开记账框，`Ctrl+F` 聚焦搜索，`ESC` 关闭模态框 | P2 |
| 批量操作 | 交易列表支持多选删除、批量修改类别 | P3 |
| 数据导出 | 支持导出 PDF 格式的月度报告 | P3 |

---

## 9. 附录

### 9.1 类别代码表

| 代码 | 名称 | 类型 |
|------|------|------|
| A | 生活 | 支出 |
| B | 聚餐 | 支出 |
| C | 烟酒 | 支出 |
| D | 用品 | 支出 |
| E | 穿搭 | 支出 |
| F | 房租 | 支出 |
| G | 水费 | 支出 |
| H | 电费 | 支出 |
| I | 网费 | 支出 |
| J | 出行 | 支出 |
| K | 投资 | 支出 |
| L | 收入 | 收入 |
| M | 娱乐 | 支出 |

### 9.2 支付方式代码表

| 代码 | 名称 |
|------|------|
| WCP | 微信 |
| ZFB | 支付宝 |
| CSH | 现金 |
| JDP | 京东白条 |
| JTC | 交通信用卡 |
| NSC | 农商信用卡 |
| OTC | 储蓄银行卡 |
| MTP | 美团 |

### 9.3 依赖清单

```text
django==5.1.4
django-crontab==0.6.0
pandas==2.2.3
openpyxl==3.1.5
python-dateutil==2.9.0.post0
python-dotenv
widget_tweaks
```

### 9.4 常用命令速查

```bash
# 启动服务
python manage.py runserver

# 数据库迁移
python manage.py makemigrations
python manage.py migrate

# 生成月度报告（上月）
python manage.py generate_report

# 生成指定月份报告并发送邮件
python manage.py generate_report --year 2026 --month 7 --email

# 强制覆盖已有报告
python manage.py generate_report --force

# 管理定时任务（Linux/Mac）
python manage.py crontab add    # 安装
python manage.py crontab show   # 查看
python manage.py crontab remove # 卸载
```

### 9.5 Web 界面手动操作速查

| 操作 | 路径 | 说明 |
|------|------|------|
| 查看月度报告 | `/reports/` | 列表展示所有历史报告 |
| 手动生成上月报告 | `/reports/` → 点击"生成上月报告" | 生成后会自动尝试发送邮件（若已配置邮箱） |
| 查看报告详情 | `/reports/<year>/<month>/` | 含收支汇总、环比趋势、类别明细、预算执行、智能建议、图表 |
| 手动发送邮件 | 报告详情页 → 点击"发送邮件" | 仅在邮件未发送时显示按钮 |
| 自动懒生成 | 访问首页 `/` | 每次打开首页自动检测，如缺失上月报告则静默生成 |

---

> **结语**：Easy_Bill 目前具备完整的记账、查询、预算、月度智能报告、导入导出与备份恢复能力。代码结构清晰，已通过 Django check 验证，数据库迁移成功，邮件推送和报告详情页均测试通过。建议下一步优先补充单元测试、优化 N+1 查询、并引入用户认证体系以支持多用户场景。
