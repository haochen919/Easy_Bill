"""
月度财务报告分析引擎
"""
from datetime import date, timedelta
from calendar import monthrange
from django.db.models import Sum, Count, Q
from django.utils import timezone
from .models import Transaction, Budget, MonthlyReport


# 类别健康阈值配置（占月收入的比例）
CATEGORY_HEALTH_THRESHOLDS = {
    'F': {'max_pct': 30.0, 'label': '房租', 'type': 'fixed'},      # 房租 ≤ 30%
    'A': {'max_pct': 20.0, 'label': '生活', 'type': 'necessary'},  # 生活 ≤ 20%
    'B': {'max_pct': 20.0, 'label': '聚餐', 'type': 'necessary'},  # 聚餐 ≤ 20%
    'C': {'max_pct': 10.0, 'label': '烟酒', 'type': 'optional'},   # 烟酒 ≤ 10%
    'D': {'max_pct': 10.0, 'label': '用品', 'type': 'necessary'},  # 用品 ≤ 10%
    'E': {'max_pct': 10.0, 'label': '穿搭', 'type': 'optional'},   # 穿搭 ≤ 10%
    'G': {'max_pct': 5.0, 'label': '水费', 'type': 'fixed'},       # 水费 ≤ 5%
    'H': {'max_pct': 5.0, 'label': '电费', 'type': 'fixed'},       # 电费 ≤ 5%
    'I': {'max_pct': 5.0, 'label': '网费', 'type': 'fixed'},       # 网费 ≤ 5%
    'J': {'max_pct': 15.0, 'label': '出行', 'type': 'necessary'},  # 出行 ≤ 15%
    'K': {'min_pct': 10.0, 'label': '投资', 'type': 'growth'},     # 投资 ≥ 10%
    'M': {'max_pct': 10.0, 'label': '娱乐', 'type': 'optional'},   # 娱乐 ≤ 10%
}

# 建议优先级权重
GROWTH_CATEGORIES = ['K']  # 投资/成长类
OPTIONAL_CATEGORIES = ['C', 'E', 'M']  # 可选消费类
FIXED_CATEGORIES = ['F', 'G', 'H', 'I']  # 固定支出类


def get_month_range(year, month):
    """获取指定年月的第一天和最后一天"""
    first_day = date(year, month, 1)
    last_day = date(year, month, monthrange(year, month)[1])
    return first_day, last_day


def get_prev_month(year, month):
    """获取上一个月的年月"""
    if month == 1:
        return year - 1, 12
    return year, month - 1


def generate_monthly_report(year, month, force=False):
    """
    生成指定年月的财务报告

    Args:
        year: 年份
        month: 月份
        force: 是否强制重新生成（覆盖已有报告）

    Returns:
        MonthlyReport 实例
    """
    year_month = f"{year}-{month:02d}"

    # 检查是否已存在
    existing = MonthlyReport.objects.filter(year_month=year_month).first()
    if existing and not force:
        return existing

    # 获取月份日期范围
    start_date, end_date = get_month_range(year, month)
    prev_year, prev_month = get_prev_month(year, month)
    prev_start, prev_end = get_month_range(prev_year, prev_month)

    # ========== 1. 基础汇总数据 ==========
    transactions = Transaction.objects.filter(
        transaction_date__gte=start_date,
        transaction_date__lte=end_date
    )

    total_income = float(transactions.filter(category_code='L').aggregate(
        total=Sum('amount')
    )['total'] or 0)

    total_expense = float(transactions.exclude(category_code='L').aggregate(
        total=Sum('amount')
    )['total'] or 0)

    transaction_count = transactions.count()
    income_count = transactions.filter(category_code='L').count()
    expense_count = transactions.exclude(category_code='L').count()

    # ========== 2. 环比数据 ==========
    prev_transactions = Transaction.objects.filter(
        transaction_date__gte=prev_start,
        transaction_date__lte=prev_end
    )

    prev_income = float(prev_transactions.filter(category_code='L').aggregate(
        total=Sum('amount')
    )['total'] or 0)

    prev_expense = float(prev_transactions.exclude(category_code='L').aggregate(
        total=Sum('amount')
    )['total'] or 0)

    prev_count = prev_transactions.count()

    # 计算环比变化率
    income_change_pct = _calc_change_pct(total_income, prev_income)
    expense_change_pct = _calc_change_pct(total_expense, prev_expense)
    count_change_pct = _calc_change_pct(transaction_count, prev_count)

    # ========== 3. 类别明细统计 ==========
    category_breakdown = []
    for code, name in Transaction.CATEGORY_CHOICES:
        if code == 'L':
            continue  # 收入单独统计

        amount = float(transactions.filter(category_code=code).aggregate(
            total=Sum('amount')
        )['total'] or 0)

        if amount == 0:
            continue

        # 占比（占支出的比例）
        expense_pct = round((amount / total_expense) * 100, 1) if total_expense > 0 else 0

        # 环比数据
        prev_amount = float(prev_transactions.filter(category_code=code).aggregate(
            total=Sum('amount')
        )['total'] or 0)
        trend_pct = _calc_change_pct(amount, prev_amount)

        category_breakdown.append({
            'code': code,
            'name': name,
            'amount': float(amount),
            'expense_pct': expense_pct,
            'income_pct': round((amount / total_income) * 100, 1) if total_income > 0 else 0,
            'prev_amount': float(prev_amount),
            'trend_pct': trend_pct,
        })

    # 按金额降序排列
    category_breakdown.sort(key=lambda x: x['amount'], reverse=True)

    # ========== 4. 预算执行分析 ==========
    budget_analysis = []
    budgets = Budget.objects.filter(
        start_date__lte=end_date
    ).filter(
        Q(end_date__gte=start_date) | Q(end_date__isnull=True)
    )

    for budget in budgets:
        spent = budget.get_spent_amount()
        remaining = budget.get_remaining_amount()
        usage_pct = budget.get_percentage_used()

        # 计算本月实际支出（预算方法可能统计整个周期，这里单独算本月）
        month_spent = Transaction.objects.filter(
            category_code=budget.category_code,
            transaction_date__gte=start_date,
            transaction_date__lte=end_date
        ).exclude(category_code='L').aggregate(
            total=Sum('amount')
        )['total'] or 0

        budget_analysis.append({
            'category_code': budget.category_code,
            'category_name': budget.get_category_code_display(),
            'budget_amount': float(budget.amount),
            'period': budget.period,
            'month_spent': float(month_spent),
            'total_spent': float(spent),
            'remaining': float(remaining),
            'usage_pct': usage_pct,
            'status': _get_budget_status(usage_pct),
        })

    budget_analysis.sort(key=lambda x: x['usage_pct'], reverse=True)

    # ========== 5. 智能建议生成 ==========
    suggestions = _generate_suggestions(
        total_income, total_expense, category_breakdown, budget_analysis
    )

    # ========== 6. 图表数据 ==========
    chart_data = {
        'category_labels': [c['name'] for c in category_breakdown],
        'category_values': [c['amount'] for c in category_breakdown],
        'budget_labels': [b['category_name'] for b in budget_analysis],
        'budget_planned': [b['budget_amount'] for b in budget_analysis],
        'budget_actual': [b['month_spent'] for b in budget_analysis],
    }

    # ========== 7. 组装报告数据 ==========
    report_data = {
        'summary': {
            'year': year,
            'month': month,
            'year_month': year_month,
            'total_income': float(total_income),
            'total_expense': float(total_expense),
            'balance': float(total_income - total_expense),
            'transaction_count': transaction_count,
            'income_count': income_count,
            'expense_count': expense_count,
        },
        'month_over_month': {
            'prev_year': prev_year,
            'prev_month': prev_month,
            'prev_income': float(prev_income),
            'prev_expense': float(prev_expense),
            'prev_count': prev_count,
            'income_change_pct': income_change_pct,
            'expense_change_pct': expense_change_pct,
            'count_change_pct': count_change_pct,
        },
        'category_breakdown': category_breakdown,
        'budget_analysis': budget_analysis,
        'suggestions': suggestions,
        'chart_data': chart_data,
    }

    # 保存到数据库
    if existing:
        existing.report_data = report_data
        existing.save()
        return existing
    else:
        return MonthlyReport.objects.create(
            year_month=year_month,
            report_data=report_data
        )


def _calc_change_pct(current, previous):
    """计算环比变化百分比"""
    if previous == 0:
        return 100.0 if current > 0 else 0.0
    return round(((current - previous) / previous) * 100, 1)


def _get_budget_status(usage_pct):
    """根据使用率返回预算状态"""
    if usage_pct >= 100:
        return 'over'
    elif usage_pct >= 80:
        return 'warning'
    elif usage_pct >= 50:
        return 'normal'
    else:
        return 'low'


def _generate_suggestions(total_income, total_expense, category_breakdown, budget_analysis):
    """
    生成智能财务建议

    Returns:
        {
            'increase': [...],   # 建议增加投入
            'decrease': [...],   # 建议减少支出
            'good_habits': [...] # 良好习惯
        }
    """
    increase = []
    decrease = []
    good_habits = []

    # 建立类别数据映射
    category_map = {c['code']: c for c in category_breakdown}
    budget_map = {b['category_code']: b for b in budget_analysis}

    # ========== 建议增加投入 ==========
    for code, config in CATEGORY_HEALTH_THRESHOLDS.items():
        if 'min_pct' not in config:
            continue

        cat_data = category_map.get(code)
        current_amount = cat_data['amount'] if cat_data else 0
        income_pct = (current_amount / total_income * 100) if total_income > 0 else 0

        if income_pct < config['min_pct']:
            suggested_amount = round(total_income * config['min_pct'] / 100, 2)
            increase.append({
                'category_code': code,
                'category_name': config['label'],
                'current_amount': float(current_amount),
                'suggested_amount': float(suggested_amount),
                'income_pct': round(income_pct, 1),
                'target_pct': config['min_pct'],
                'reason': f"本月{config['label']}支出仅占收入的{income_pct:.1f}%，低于健康阈值{config['min_pct']:.0f}%，建议适当增加投入以提升长期财务健康度。",
                'type': 'health_threshold',
            })

    # 预算使用率过低（< 50% 且预算金额 > 0）
    for budget in budget_analysis:
        if budget['usage_pct'] < 50 and budget['budget_amount'] > 0:
            # 检查是否属于必要/固定支出类别
            code = budget['category_code']
            if code in OPTIONAL_CATEGORIES:
                continue  # 可选消费预算剩余多不算问题

            increase.append({
                'category_code': code,
                'category_name': budget['category_name'],
                'current_amount': budget['month_spent'],
                'suggested_amount': budget['budget_amount'],
                'usage_pct': budget['usage_pct'],
                'reason': f"本月{budget['category_name']}预算使用率仅{budget['usage_pct']:.0f}%，若该类别为必要支出，建议检查是否遗漏记录或适当增加投入。",
                'type': 'low_budget_usage',
            })

    # ========== 建议减少支出 ==========
    for code, config in CATEGORY_HEALTH_THRESHOLDS.items():
        if 'max_pct' not in config:
            continue

        cat_data = category_map.get(code)
        if not cat_data:
            continue

        income_pct = (cat_data['amount'] / total_income * 100) if total_income > 0 else 0

        if income_pct > config['max_pct']:
            suggested_amount = round(total_income * config['max_pct'] / 100, 2)
            decrease.append({
                'category_code': code,
                'category_name': config['label'],
                'current_amount': cat_data['amount'],
                'suggested_amount': float(suggested_amount),
                'income_pct': round(income_pct, 1),
                'target_pct': config['max_pct'],
                'reason': f"本月{config['label']}支出占收入的{income_pct:.1f}%，超过健康阈值{config['max_pct']:.0f}%，建议适当控制此类消费。",
                'type': 'health_threshold',
            })

    # 超支预算
    for budget in budget_analysis:
        if budget['status'] == 'over':
            decrease.append({
                'category_code': budget['category_code'],
                'category_name': budget['category_name'],
                'current_amount': budget['month_spent'],
                'budget_amount': budget['budget_amount'],
                'over_amount': round(budget['month_spent'] - budget['budget_amount'], 2),
                'reason': f"本月{budget['category_name']}支出¥{budget['month_spent']:.2f}，已超预算¥{budget['month_spent'] - budget['budget_amount']:.2f}，建议下月控制此类支出。",
                'type': 'over_budget',
            })

    # 异常增长（环比增长 > 50% 且金额 > 500）
    for cat_data in category_breakdown:
        if cat_data['trend_pct'] > 50 and cat_data['amount'] > 500:
            # 排除收入增长（虽然收入已在类别中排除）
            code = cat_data['code']
            if code in FIXED_CATEGORIES:
                continue  # 固定支出增长通常正常（如房租调整）

            decrease.append({
                'category_code': code,
                'category_name': cat_data['name'],
                'current_amount': cat_data['amount'],
                'prev_amount': cat_data['prev_amount'],
                'trend_pct': cat_data['trend_pct'],
                'reason': f"本月{cat_data['name']}支出较上月激增{cat_data['trend_pct']:.0f}%，建议关注此类消费是否有异常。",
                'type': 'abnormal_growth',
            })

    # ========== 良好习惯 ==========
    for budget in budget_analysis:
        if budget['status'] in ['normal', 'low']:
            code = budget['category_code']
            cat_data = category_map.get(code)
            if cat_data and cat_data['trend_pct'] < -10:
                good_habits.append({
                    'category_code': code,
                    'category_name': budget['category_name'],
                    'current_amount': budget['month_spent'],
                    'prev_amount': cat_data['prev_amount'],
                    'trend_pct': cat_data['trend_pct'],
                    'reason': f"本月{budget['category_name']}支出较上月下降{abs(cat_data['trend_pct']):.0f}%，且控制在预算范围内，继续保持！",
                    'type': 'saving_improved',
                })

    # 如果整体支出下降且结余为正
    if total_income > total_expense:
        mom = _calc_change_pct(total_expense, 0)  # dummy
        # 这里需要重新获取环比的支出变化
        # 已经在 report_data 中计算了，建议在视图层处理整体结余表扬
        pass

    return {
        'increase': increase,
        'decrease': decrease,
        'good_habits': good_habits,
    }


def send_report_email(report, base_url=''):
    """
    发送报告邮件

    Args:
        report: MonthlyReport 实例
        base_url: 应用基础 URL，用于生成报告链接

    Returns:
        bool: 是否发送成功
    """
    from django.core.mail import send_mail
    from django.template.loader import render_to_string
    from django.conf import settings
    from django.utils.html import strip_tags

    if not settings.REPORT_EMAIL_TO:
        return False

    report_data = report.report_data
    summary = report_data['summary']
    suggestions = report_data['suggestions']

    year_month = summary['year_month']
    subject = f'【Easy Bill】{year_month} 财务报告'

    # 构建报告链接
    report_url = f"{base_url}/reports/{summary['year']}/{summary['month']}/"

    html_message = render_to_string('emails/monthly_report.html', {
        'report': report,
        'summary': summary,
        'suggestions': suggestions,
        'report_url': report_url,
    })

    plain_message = strip_tags(html_message)

    try:
        send_mail(
            subject=subject,
            message=plain_message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[settings.REPORT_EMAIL_TO],
            html_message=html_message,
            fail_silently=False,
        )
        report.email_sent = True
        report.email_sent_at = timezone.now()
        report.save()
        return True
    except Exception as e:
        print(f"邮件发送失败: {e}")
        return False
