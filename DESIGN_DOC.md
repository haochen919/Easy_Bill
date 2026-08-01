# Easy_Bill 设计文档

> **版本**：v1.0  
> **日期**：2026-07-31  
> **作者**：Claude Code  

---

## 1. 项目概述

### 1.1 项目定位
**Easy_Bill** 是一款面向个人用户的本地化记账 Web 应用，旨在帮助用户记录日常收支、管理预算、分析消费习惯，并支持数据的导入导出与备份恢复。

### 1.2 核心特性
- **零部署成本**：纯 Django + SQLite，单进程即可运行
- **全平台访问**：响应式 Web 设计，支持桌面端与移动端
- **数据自主权**：数据存储在本地，支持 Excel 导入导出和 JSON 备份
- **可视化分析**：集成 Chart.js 提供多维度消费图表

---

## 2. 技术架构

### 2.1 技术栈

| 层级 | 技术选型 | 版本 | 说明 |
|------|---------|------|------|
| 后端框架 | Django | 5.1.4 | Python Web 框架 |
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
│   ├── tests.py               # 单元测试（当前为空）
│   ├── apps.py                # 应用配置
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
│       ├── record.html        # 记录页（预留）
│       └── success.html       # 成功提示页
├── templates/                 # 全局模板
│   └── base.html              # 基础布局模板
├── manage.py                  # Django 管理命令入口
├── requrements.txt            # Python 依赖列表（⚠️ 拼写错误）
├── environment.yml            # Conda 环境配置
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
┌─────────────┐     ┌─────────────┐
│ Bootstrap 5 │     │  Chart.js   │
│  (CDN CSS)  │     │  (CDN JS)   │
└─────────────┘     └─────────────┘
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
│    created_at       │         │   CATEGORY_CHOICES  │   │
│    updated_at       │         ├─────────────────────┤   │
└─────────────────────┘         │ A: 生活             │───┘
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
├── ④ 数据管理模块
│   ├── JSON 备份（全量数据导出）
│   ├── JSON 恢复（支持覆盖/追加模式）
│   └── Excel 模板下载（标准化导入格式）
│
└── ⑤ 系统模块
    ├── Django Admin 后台管理
    └── 消息通知（操作成功/失败提示）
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
| `/backup-restore/` | `backup_restore` | backup_restore | 备份恢复页面 |
| `/backup-data/` | `backup_data` | backup_data | 执行备份 |
| `/restore-data/` | `restore_data` | restore_data | 执行恢复 |
| `/admin/` | admin.site.urls | - | Django 管理后台 |

### 4.3 视图交互流程

#### 首页记账流程
```
用户访问首页 /
    ├── 展示本月收支结余统计卡片
    ├── 展示最近 10 条交易记录
    ├── 提供"记一笔"模态框（Bootstrap Modal）
    │       ├── 填写表单 → AJAX POST 到 /add/
    │       ├── 成功 → 浮动提示 + 页面刷新
    │       └── "提交并继续" → 清空表单保留日期，可连续录入
    └── 快捷记账按钮（localStorage 存储常用交易模板）
```

#### 查询统计流程
```
用户访问 /query/
    ├── 默认重定向到 ?date_range=this_month
    ├── 提供多维度筛选表单（GET 请求）
    ├── 后端根据筛选条件聚合数据
    ├── 生成 Chart.js 所需的 JSON 数据注入模板
    └── 前端渲染三个图表（类别分布/月度趋势/支付方式）
```

---

## 5. 前端设计

### 5.1 布局体系

采用 **单页应用风格的多页面架构**：

- **基础布局** (`templates/base.html`)：
  - 响应式容器（最大宽度 1000px）
  - Bootstrap 5 + 自定义 CSS 变量主题
  - CDN 引入所有外部依赖（无本地静态文件）
  - 移动端底部固定导航栏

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
pip install -r requrements.txt

# 2. 数据库迁移
python manage.py migrate

# 3. 创建管理员
python manage.py createsuperuser

# 4. 启动服务（通过 .env 配置 HOST 和 PORT）
python manage.py runserver
```

---

## 7. 已知问题与风险

### 7.1 代码缺陷（运行时错误）

1. **导入缺失** (`uibill/views.py`)：
   - `reverse`（`django.urls`）未导入，但 `add_transaction` 视图中使用
   - `get_object_or_404`（`django.shortcuts`）未导入，但预算编辑/删除视图中使用
   - `timezone`（`django.utils`）未导入，但 `add_transaction` 和 `backup_data` 中使用
   - `Budget` 模型未导入，但预算相关视图中使用
   - `BudgetForm` 未导入，但预算相关视图中使用

   > **影响**：预算管理和部分记账功能会在运行时抛出 `NameError`。

2. **函数重复定义** (`uibill/views.py`)：
   - `download_template` 被定义了两次（第 158 行和第 574 行），第二次定义会覆盖第一次。

3. **文件名拼写错误**：
   - `requrements.txt` 应为 `requirements.txt`（缺少字母 "i"）。

### 7.2 设计缺陷

1. **无用户认证系统**：当前无任何登录机制，数据对所有能访问服务的人可见。
2. **无分页机制**：`query_transactions` 返回全部符合条件的记录，数据量大时性能差。
3. **日期筛选逻辑冗余**：`query_transactions` 和 `export_transactions` 中有几乎完全相同的日期筛选代码块（约 50 行重复）。
4. **预算计算效率**：`Budget.get_spent_amount()` 每次访问都触发数据库聚合查询，列表页 N 条预算会触发 N+1 次查询。
5. **AJAX 错误处理不完善**：首页提交失败时仅显示简单提示，未展示具体字段错误。

---

## 8. 功能建议与演进路线

### 8.1 短期改进（1-2 周）

#### P0 - 修复运行时错误
- [ ] 补充 `views.py` 缺失的导入（`reverse`, `get_object_or_404`, `timezone`, `Budget`, `BudgetForm`）
- [ ] 合并/清理重复的 `download_template` 函数
- [ ] 重命名 `requrements.txt` → `requirements.txt`

#### P1 - 代码质量
- [ ] 提取日期筛选逻辑为独立函数或 QuerySet 扩展，消除 `query_transactions` 与 `export_transactions` 的重复代码
- [ ] 为 `budget_list` 视图添加 `select_related` 或预计算逻辑，解决 N+1 查询问题
- [ ] 为 `query_transactions` 添加分页（Django Paginator）

#### P2 - 基础安全
- [ ] 将 `SECRET_KEY` 移入环境变量
- [ ] 生产环境关闭 `DEBUG`，限制 `ALLOWED_HOSTS`

### 8.2 中期功能（1-2 月）

#### 用户与权限体系
- [ ] 引入 Django 内置用户认证（注册/登录/登出）
- [ ] 所有数据模型添加 `user` 外键，实现多用户数据隔离
- [ ] 可选：家庭成员子账户（一个主账户管理多个子账户）

#### 数据增强
- [ ] **周期性交易自动记账**：基于 `is_recurring` 字段，提供定时任务（django-crontab / celery）自动生成月度/年度固定支出记录
- [ ] **附件上传**：支持上传发票、小票图片（使用 `ImageField` + 本地存储）
- [ ] **多币种支持**：增加货币字段和汇率换算（适用于外币消费场景）

#### 分析增强
- [ ] **年度对比分析**：今年 vs 去年同期消费对比
- [ ] **消费异常预警**：某类别支出超过历史同期平均值 150% 时触发警告
- [ ] **预算预警通知**：预算使用达到 80% / 100% 时，在首页显示醒目的警告横幅

### 8.3 长期演进（3-6 月）

#### 架构升级
- [ ] **前后端分离**：Django 作为纯 API 后端（Django REST Framework），前端迁移至 Vue 3 / React
- [ ] **数据库升级**：SQLite → PostgreSQL，支持更复杂的统计查询和并发访问
- [ ] **容器化部署**：提供 Dockerfile 和 docker-compose.yml，支持一键部署

#### 智能化功能
- [ ] **AI 自动分类**：根据描述文字自动推荐消费类别（基于规则引擎或轻量级 ML 模型）
- [ ] **智能预算建议**：根据历史消费数据，自动为各类别生成下月预算建议
- [ ] **自然语言记账**：输入"今天午餐花了35块"自动解析为结构化记录

#### 生态集成
- [ ] **微信/支付宝账单自动导入**：解析微信/支付宝导出的 CSV 账单文件
- [ ] **数据同步**：支持 WebDAV / 坚果云同步，实现多设备数据共享
- [ ] **移动端 App**：使用 Tauri / Flutter 打包为桌面/移动端原生应用

### 8.4 用户体验优化建议

| 优化点 | 具体建议 |
|--------|---------|
| 首页加载 | 统计卡片和最近记录改用 AJAX 异步加载，提升首屏速度 |
| 表单体验 | 金额输入框自动聚焦、Enter 键快捷提交、类别选择增加图标 |
| 数据展示 | 交易列表增加"今日"/"昨日"分组标签，提升可读性 |
| 图表交互 | 图表支持点击下钻（点击饼图某类别 → 筛选该类别明细） |
| 深色模式 | 增加 CSS 变量切换，支持系统级深色模式适配 |
| 键盘快捷键 | `Ctrl+N` 打开记账框，`Ctrl+F` 聚焦搜索，`ESC` 关闭模态框 |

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
pandas==2.2.3
openpyxl==3.1.5
python-dateutil==2.9.0.post0
python-dotenv          # 从 manage.py 推断
widget_tweaks          # 从 settings.py 推断
```

---

> **结语**：Easy_Bill 作为一款个人记账工具，已经具备了完整的记账、查询、预算、导入导出等核心能力，代码结构清晰，功能可用。建议优先修复运行时导入缺失问题，随后逐步完善用户体系和数据安全，最终向智能化和多端同步方向演进。
