import pandas as pd
import json
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.contrib import messages
from django.db import transaction
from django.db.models import Sum, Q
from django.db.models.functions import TruncMonth
from django.utils import timezone
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from .models import Transaction, Budget, MonthlyReport
from .forms import TransactionForm, TransactionQueryForm, BudgetForm


def _auto_generate_missing_report():
    """
    自动检测并生成缺失的上月报告。
    采用懒生成策略：应用启动/首页访问时触发，无需定时任务。
    """
    from .reports import generate_monthly_report
    from datetime import date

    today = date.today()

    # 计算上个月
    if today.month == 1:
        year = today.year - 1
        month = 12
    else:
        year = today.year
        month = today.month - 1

    year_month = f"{year}-{month:02d}"

    # 如果上个月的报告不存在，则自动生成
    if not MonthlyReport.objects.filter(year_month=year_month).exists():
        try:
            generate_monthly_report(year, month)
            return year_month
        except Exception:
            # 静默失败，不影响用户正常使用首页
            pass
    return None


def home(request):
    # 自动检测并生成缺失的报告（懒生成）
    auto_generated = _auto_generate_missing_report()
    if auto_generated:
        messages.info(request, f'已自动为您生成 {auto_generated} 的月度财务报告。')

    # 获取最近的10条记录
    recent_transactions = Transaction.objects.all().order_by('-transaction_date')[:10]

    # 获取当前月份的数据
    today = datetime.now().date()
    first_day_of_month = today.replace(day=1)

    # 计算本月支出
    monthly_expense = Transaction.objects.filter(
        transaction_date__gte=first_day_of_month,
        transaction_date__lte=today
    ).exclude(
        category_code='L'  # 排除收入类别
    ).aggregate(
        total=Sum('amount')
    )['total'] or 0

    # 计算本月收入
    monthly_income = Transaction.objects.filter(
        transaction_date__gte=first_day_of_month,
        transaction_date__lte=today,
        category_code='L'  # 只包括收入类别
    ).aggregate(
        total=Sum('amount')
    )['total'] or 0

    # 格式化
    monthly_expense = round(monthly_expense, 2)
    monthly_income = round(monthly_income, 2)

    # 计算本月结余
    monthly_balance = monthly_income - monthly_expense

    # 从session获取上次的数据
    transaction_data = request.session.get('transaction_data', {})
    initial_data = {
        'transaction_date': transaction_data.get('transaction_date'),
        'category_code': transaction_data.get('category'),
        'payment_method': transaction_data.get('payment'),
    }
    form = TransactionForm(initial=initial_data)

    return render(request, 'home.html', {
        'form': form,
        'transaction_data': request.session.get('transaction_data', {}),
        'recent_transactions': recent_transactions,
        'monthly_expense': monthly_expense,
        'monthly_income': monthly_income,
        'monthly_balance': monthly_balance,
        'auto_generated': auto_generated,
    })

def add_transaction(request):
    if request.method == 'POST':
        form = TransactionForm(request.POST)
        if form.is_valid():
            transaction = form.save()
            
            # 检查是否是AJAX请求
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': True,
                    'id': transaction.id
                })
            
            # 检查是否需要继续添加
            if 'continue' in request.POST:
                messages.success(request, '交易记录已添加！')
                return redirect(f"{reverse('home')}?open_modal=true")
            
            # 普通提交也添加成功消息
            messages.success(request, '交易记录已添加！')
            return redirect('home')
        else:
            # 如果是AJAX请求，返回错误信息
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                errors = {field: str(error[0]) for field, error in form.errors.items()}
                return JsonResponse({
                    'success': False,
                    'error': '表单验证失败',
                    'errors': errors
                })
    else:
        form = TransactionForm(initial={'transaction_date': timezone.now().date()})
    
    return render(request, 'add_transaction.html', {'form': form})

def success_view(request):
    # 如果是从iframe中访问的，返回success.html
    if request.META.get('HTTP_SEC_FETCH_DEST') == 'iframe':
        return render(request, 'success.html')
    # 否则重定向到主页
    return redirect('home')

def import_excel(request):
    if request.method == 'POST' and request.FILES.get('excel_file'):
        excel_file = request.FILES['excel_file']
        try:
            # 读取Excel文件
            df = pd.read_excel(excel_file)
            
            # 数据预处理
            # 1. 处理日期
            df['transaction_date'] = pd.to_datetime(df['transaction_date']).dt.date
            
            # 2. 处理空值
            df = df.fillna({
                'amount': 0,
                'category_code': '',
                'description': '',
                'payment_method': '',
                'order_number': ''
            })
            
            # 3. 确保金额为数字类型
            df['amount'] = pd.to_numeric(df['amount'], errors='coerce')
            
            # 开始批量导入
            with transaction.atomic():
                for _, row in df.iterrows():
                    # 跳过金额为空或0的行
                    if pd.isna(row['amount']) or row['amount'] == 0:
                        continue
                        
                    Transaction.objects.create(
                        transaction_date=row['transaction_date'],
                        amount=row['amount'],
                        category_code=row['category_code'],
                        description=row['description'],
                        payment_method=row['payment_method'],
                        order_number=row['order_number'] if pd.notna(row['order_number']) else None
                    )
            
            messages.success(request, f'成功导入 {len(df)} 条记录！')
            return redirect('home')  # 成功后重定向到主页
            
        except Exception as e:
            messages.error(request, f'导入失败：{str(e)}')
            print(f"导入错误详情: {str(e)}")
            
    return render(request, 'import_excel.html')

def query_transactions(request):
    # 添加默认的时间范围
    if not request.GET:
        return redirect(f"{request.path}?date_range=this_month")

    form = TransactionQueryForm(request.GET)
    transactions = Transaction.objects.all()
    
    # 处理排序
    sort = request.GET.get('sort', '-transaction_date')
    transactions = transactions.order_by(sort)

    resolved_start_date = None
    resolved_end_date = None
    
    # 处理筛选条件
    if form.is_valid():
        # 支付方式筛选
        if form.cleaned_data.get('payment_method'):
            transactions = transactions.filter(payment_method=form.cleaned_data['payment_method'])
        
        # 类别筛选
        if form.cleaned_data.get('category_code'):
            transactions = transactions.filter(category_code=form.cleaned_data['category_code'])
        
        # 日期范围筛选
        date_range = form.cleaned_data.get('date_range')
        if date_range:
            today = datetime.now().date()

            if date_range == '7days':
                resolved_start_date = today - timedelta(days=7)
                resolved_end_date = today
                transactions = transactions.filter(transaction_date__gte=resolved_start_date)

            elif date_range == '15days':
                resolved_start_date = today - timedelta(days=15)
                resolved_end_date = today
                transactions = transactions.filter(transaction_date__gte=resolved_start_date)

            elif date_range == 'this_month':
                resolved_start_date = today.replace(day=1)
                resolved_end_date = today
                transactions = transactions.filter(transaction_date__gte=resolved_start_date)

            elif date_range == 'last_month':
                last_month = today.replace(day=1) - timedelta(days=1)
                resolved_start_date = last_month.replace(day=1)
                resolved_end_date = today.replace(day=1) - timedelta(days=1)
                transactions = transactions.filter(
                    transaction_date__gte=resolved_start_date,
                    transaction_date__lte=resolved_end_date
                )

            elif date_range == 'this_quarter':
                current_quarter = (today.month - 1) // 3 + 1
                resolved_start_date = today.replace(month=(current_quarter-1)*3+1, day=1)
                resolved_end_date = today
                transactions = transactions.filter(transaction_date__gte=resolved_start_date)

            elif date_range == 'last_quarter':
                current_quarter = (today.month - 1) // 3 + 1
                if current_quarter == 1:
                    resolved_start_date = today.replace(year=today.year-1, month=10, day=1)
                    resolved_end_date = today.replace(year=today.year-1, month=12, day=31)
                else:
                    resolved_start_date = today.replace(month=((current_quarter-2)*3+1), day=1)
                    end_month = (current_quarter-1)*3
                    resolved_end_date = (today.replace(month=end_month+1, day=1) - timedelta(days=1))
                transactions = transactions.filter(
                    transaction_date__gte=resolved_start_date,
                    transaction_date__lte=resolved_end_date
                )

            elif date_range == 'this_year':
                resolved_start_date = today.replace(month=1, day=1)
                resolved_end_date = today
                transactions = transactions.filter(transaction_date__gte=resolved_start_date)

            elif date_range == 'last_year':
                resolved_start_date = today.replace(year=today.year-1, month=1, day=1)
                resolved_end_date = today.replace(year=today.year-1, month=12, day=31)
                transactions = transactions.filter(
                    transaction_date__gte=resolved_start_date,
                    transaction_date__lte=resolved_end_date
                )

            elif date_range == 'custom':
                resolved_start_date = form.cleaned_data.get('start_date')
                resolved_end_date = form.cleaned_data.get('end_date')
                if resolved_start_date:
                    transactions = transactions.filter(transaction_date__gte=resolved_start_date)
                if resolved_end_date:
                    transactions = transactions.filter(transaction_date__lte=resolved_end_date)
        
        # 金额范围筛选
        if form.cleaned_data.get('min_amount'):
            transactions = transactions.filter(amount__gte=form.cleaned_data['min_amount'])
        if form.cleaned_data.get('max_amount'):
            transactions = transactions.filter(amount__lte=form.cleaned_data['max_amount'])
        
        # 搜索条件
        if form.cleaned_data.get('search_term'):
            search_term = form.cleaned_data['search_term']
            transactions = transactions.filter(
                Q(description__icontains=search_term) | 
                Q(tags__icontains=search_term) | 
                Q(notes__icontains=search_term)
            )
    
    # 准备图表数据
    chart_data = prepare_chart_data(transactions, start_date=resolved_start_date, end_date=resolved_end_date)
    
    return render(request, 'query.html', {
        'form': form,
        'transactions': transactions,
        'chart_data_json': json.dumps(chart_data),
        'sort': sort
    })

def prepare_chart_data(transactions, start_date=None, end_date=None):
    # 类别分布数据
    category_data = {}
    for transaction in transactions:
        if transaction.category_code != 'L':  # 排除收入类别
            category = transaction.get_category_code_display()
            if category in category_data:
                category_data[category] += float(transaction.amount)
            else:
                category_data[category] = float(transaction.amount)
    
    # 按金额排序
    sorted_categories = sorted(category_data.items(), key=lambda x: x[1], reverse=True)
    category_labels = [item[0] for item in sorted_categories]
    category_values = [item[1] for item in sorted_categories]
    
    # 月度趋势数据
    use_daily = False
    if start_date and end_date:
        span_days = (end_date - start_date).days + 1
        use_daily = span_days <= 30

    # 选择分组格式
    fmt = '%Y-%m-%d' if use_daily else '%Y-%m'

    # 聚合数据
    expense_by_key = {}
    income_by_key = {}
    for t in transactions:
        key = t.transaction_date.strftime(fmt)
        if t.category_code == 'L':  # 收入
            income_by_key[key] = income_by_key.get(key, 0) + float(t.amount)
        else:  # 支出
            expense_by_key[key] = expense_by_key.get(key, 0) + float(t.amount)

    # 生成完整的标签序列（补齐空白日期/月份）
    labels = []
    if start_date and end_date:
        if use_daily:
            # 按天补齐
            curr = start_date
            while curr <= end_date:
                labels.append(curr.strftime(fmt))
                curr += timedelta(days=1)
        else:
            # 按月补齐（从每月1号开始）
            m_start = start_date.replace(day=1)
            m_end = end_date.replace(day=1)
            curr = m_start
            while curr <= m_end:
                labels.append(curr.strftime(fmt))
                curr = (curr + relativedelta(months=1))
    else:
        # 无明确范围时，退化为已有键的并集排序
        labels = sorted(set(list(expense_by_key.keys()) + list(income_by_key.keys())))

    expense_values = [expense_by_key.get(k, 0) for k in labels]
    income_values = [income_by_key.get(k, 0) for k in labels]

    # 支付方式分布
    payment_data = {}
    for transaction in transactions:
        if transaction.category_code != 'L':  # 排除收入
            payment = transaction.get_payment_method_display()
            if payment in payment_data:
                payment_data[payment] += float(transaction.amount)
            else:
                payment_data[payment] = float(transaction.amount)
    
    # 按金额排序
    sorted_payments = sorted(payment_data.items(), key=lambda x: x[1], reverse=True)
    payment_labels = [item[0] for item in sorted_payments]
    payment_values = [item[1] for item in sorted_payments]
    
    return {
        'categories': {
            'labels': category_labels,
            'data': category_values
        },
        'monthly': {
            'labels': labels,
            'expense_data': expense_values,
            'income_data': income_values
        },
        'payments': {
            'labels': payment_labels,
            'data': payment_values
        }
    }

# 在views.py中添加预算相关视图

def budget_list(request):
    budgets = Budget.objects.all().order_by('category_code')
    
    # 计算每个预算的使用情况
    for budget in budgets:
        budget.spent = budget.get_spent_amount()
        budget.remaining = budget.get_remaining_amount()
        budget.percentage = budget.get_percentage_used()
    
    return render(request, 'budget_list.html', {
        'budgets': budgets
    })

def add_budget(request):
    if request.method == 'POST':
        form = BudgetForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, '预算设置已保存！')
            return redirect('budget_list')
    else:
        form = BudgetForm()
    
    return render(request, 'budget_form.html', {
        'form': form,
        'title': '添加预算'
    })

def edit_budget(request, pk):
    budget = get_object_or_404(Budget, pk=pk)
    
    if request.method == 'POST':
        form = BudgetForm(request.POST, instance=budget)
        if form.is_valid():
            form.save()
            messages.success(request, '预算已更新！')
            return redirect('budget_list')
    else:
        form = BudgetForm(instance=budget)
    
    return render(request, 'budget_form.html', {
        'form': form,
        'title': '编辑预算',
        'budget': budget
    })

def delete_budget(request, pk):
    budget = get_object_or_404(Budget, pk=pk)
    
    if request.method == 'POST':
        budget.delete()
        messages.success(request, '预算已删除！')
        return redirect('budget_list')
    
    return render(request, 'confirm_delete.html', {
        'object': budget,
        'title': '删除预算'
    })


def export_transactions(request):
    """导出交易记录为Excel文件"""
    # 获取筛选后的交易记录
    form = TransactionQueryForm(request.GET)
    transactions = Transaction.objects.all()
    
    # 应用与查询相同的筛选条件
    if form.is_valid():
        # 支付方式筛选
        if form.cleaned_data.get('payment_method'):
            transactions = transactions.filter(payment_method=form.cleaned_data['payment_method'])
        
        # 类别筛选
        if form.cleaned_data.get('category_code'):
            transactions = transactions.filter(category_code=form.cleaned_data['category_code'])
        
        # 日期范围筛选
        date_range = form.cleaned_data.get('date_range')
        if date_range:
            today = datetime.now().date()
            
            if date_range == '7days':
                start_date = today - timedelta(days=7)
                transactions = transactions.filter(transaction_date__gte=start_date)
            elif date_range == '15days':
                start_date = today - timedelta(days=15)
                transactions = transactions.filter(transaction_date__gte=start_date)
            elif date_range == 'this_month':
                start_date = today.replace(day=1)
                transactions = transactions.filter(transaction_date__gte=start_date)
            elif date_range == 'last_month':
                last_month = today.replace(day=1) - timedelta(days=1)
                start_date = last_month.replace(day=1)
                end_date = today.replace(day=1) - timedelta(days=1)
                transactions = transactions.filter(transaction_date__gte=start_date, transaction_date__lte=end_date)
            elif date_range == 'this_quarter':
                current_quarter = (today.month - 1) // 3 + 1
                start_date = today.replace(month=(current_quarter-1)*3+1, day=1)
                transactions = transactions.filter(transaction_date__gte=start_date)
            elif date_range == 'last_quarter':
                current_quarter = (today.month - 1) // 3 + 1
                if current_quarter == 1:
                    start_date = today.replace(year=today.year-1, month=10, day=1)
                    end_date = today.replace(year=today.year-1, month=12, day=31)
                else:
                    start_date = today.replace(month=((current_quarter-2)*3+1), day=1)
                    end_month = (current_quarter-1)*3
                    end_date = (today.replace(month=end_month+1, day=1) - timedelta(days=1))
                transactions = transactions.filter(transaction_date__gte=start_date, transaction_date__lte=end_date)
            elif date_range == 'this_year':
                start_date = today.replace(month=1, day=1)
                transactions = transactions.filter(transaction_date__gte=start_date)
            elif date_range == 'last_year':
                start_date = today.replace(year=today.year-1, month=1, day=1)
                end_date = today.replace(year=today.year-1, month=12, day=31)
                transactions = transactions.filter(transaction_date__gte=start_date, transaction_date__lte=end_date)
            elif date_range == 'custom':
                # 处理自定义日期范围
                start_date = form.cleaned_data.get('start_date')
                end_date = form.cleaned_data.get('end_date')
                if start_date:
                    transactions = transactions.filter(transaction_date__gte=start_date)
                if end_date:
                    transactions = transactions.filter(transaction_date__lte=end_date)
        
        # 金额范围筛选
        if form.cleaned_data.get('min_amount'):
            transactions = transactions.filter(amount__gte=form.cleaned_data['min_amount'])
        if form.cleaned_data.get('max_amount'):
            transactions = transactions.filter(amount__lte=form.cleaned_data['max_amount'])
        
        # 搜索条件
        if form.cleaned_data.get('search_term'):
            search_term = form.cleaned_data['search_term']
            transactions = transactions.filter(
                Q(description__icontains=search_term) | 
                Q(tags__icontains=search_term) | 
                Q(notes__icontains=search_term)
            )
    
    # 创建DataFrame
    data = []
    for t in transactions:
        data.append({
            '交易日期': t.transaction_date,
            '金额': t.amount,
            '类别': t.get_category_code_display(),
            '类别代码': t.category_code,
            '描述': t.description,
            '支付方式': t.get_payment_method_display(),
            '支付方式代码': t.payment_method,
            '订单编号': t.order_number,
            '标签': t.tags,
            '位置': t.location,
            '周期性': '是' if t.is_recurring else '否',
            '备注': t.notes
        })
    
    df = pd.DataFrame(data)
    
    # 创建响应
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename=transactions.xlsx'
    
    # 写入Excel
    with pd.ExcelWriter(response, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='交易记录')
        
        # 获取工作表
        worksheet = writer.sheets['交易记录']
        
        # 调整列宽
        for idx, col in enumerate(df.columns):
            max_len = max(
                df[col].astype(str).map(len).max(),
                len(col)
            ) + 2
            worksheet.column_dimensions[chr(65 + idx)].width = max_len
    
    return response

def download_template(request):
    """下载Excel导入模板"""
    # 创建示例数据
    data = [
        {
            'transaction_date': datetime.now().date(),
            'amount': 100.00,
            'category_code': 'A',
            'description': '超市购物',
            'payment_method': 'WCP',
            'order_number': '2023ABCD1234',
            'tags': '日常,食品',
            'location': '家乐福超市',
            'is_recurring': False,
            'notes': '周末采购'
        },
        {
            'transaction_date': datetime.now().date(),
            'amount': 200.00,
            'category_code': 'B',
            'description': '晚餐',
            'payment_method': 'ZFB',
            'order_number': '',
            'tags': '聚餐,朋友',
            'location': '海底捞',
            'is_recurring': False,
            'notes': '朋友聚会'
        },
        {
            'transaction_date': datetime.now().date(),
            'amount': 1500.00,
            'category_code': 'L',
            'description': '工资',
            'payment_method': 'OTC',
            'order_number': '',
            'tags': '收入,工资',
            'location': '',
            'is_recurring': True,
            'notes': '每月工资'
        }
    ]
    
    df = pd.DataFrame(data)
    
    # 创建响应
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename=transaction_template.xlsx'
    
    # 写入Excel
    with pd.ExcelWriter(response, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='导入模板')
        
        # 获取工作表
        worksheet = writer.sheets['导入模板']
        
        # 添加说明工作表
        workbook = writer.book
        instructions = workbook.create_sheet('使用说明')
        
        # 添加说明内容
        instructions['A1'] = '字段说明'
        instructions['A2'] = 'transaction_date: 交易日期，格式为YYYY-MM-DD'
        instructions['A3'] = 'amount: 金额，数字格式'
        instructions['A4'] = 'category_code: 类别代码，参考下方类别代码表'
        instructions['A5'] = 'description: 交易描述'
        instructions['A6'] = 'payment_method: 支付方式代码，参考下方支付方式代码表'
        instructions['A7'] = 'order_number: 订单编号（可选）'
        instructions['A8'] = 'tags: 标签，多个标签用逗号分隔（可选）'
        instructions['A9'] = 'location: 交易地点（可选）'
        instructions['A10'] = 'is_recurring: 是否为周期性交易，True或False（可选）'
        instructions['A11'] = 'notes: 备注（可选）'
        
        instructions['A13'] = '类别代码表'
        for i, (code, name) in enumerate(Transaction.CATEGORY_CHOICES):
            instructions[f'A{14+i}'] = f'{code}: {name}'
        
        instructions['C13'] = '支付方式代码表'
        for i, (code, name) in enumerate(Transaction.PAYMENT_CHOICES):
            instructions[f'C{14+i}'] = f'{code}: {name}'
        
        # 调整列宽
        for col in ['A', 'C']:
            instructions.column_dimensions[col].width = 40
    
    return response

def backup_restore(request):
    """备份和恢复数据页面"""
    return render(request, 'backup_restore.html')

def backup_data(request):
    """备份所有数据到JSON文件"""
    # 获取所有交易记录
    transactions = Transaction.objects.all()
    transaction_data = []
    
    for t in transactions:
        transaction_data.append({
            'transaction_date': t.transaction_date.isoformat(),
            'amount': str(t.amount),
            'category_code': t.category_code,
            'description': t.description,
            'payment_method': t.payment_method,
            'order_number': t.order_number,
            'tags': t.tags,
            'location': t.location,
            'is_recurring': t.is_recurring,
            'notes': t.notes,
        })
    
    # 获取所有预算
    budgets = Budget.objects.all()
    budget_data = []
    
    for b in budgets:
        budget_data.append({
            'category_code': b.category_code,
            'amount': str(b.amount),
            'period': b.period,
            'start_date': b.start_date.isoformat(),
            'end_date': b.end_date.isoformat() if b.end_date else None,
        })
    
    # 创建完整的备份数据
    backup = {
        'transactions': transaction_data,
        'budgets': budget_data,
        'backup_date': timezone.now().isoformat(),
        'version': '1.0'
    }
    
    # 创建响应
    response = HttpResponse(
        json.dumps(backup, indent=2),
        content_type='application/json'
    )
    response['Content-Disposition'] = f'attachment; filename=easy_bill_backup_{timezone.now().strftime("%Y%m%d_%H%M%S")}.json'
    
    return response

@transaction.atomic
def restore_data(request):
    """从JSON文件恢复数据"""
    if request.method != 'POST' or 'backup_file' not in request.FILES:
        messages.error(request, '请选择备份文件')
        return redirect('backup_restore')
    
    backup_file = request.FILES['backup_file']
    
    try:
        # 读取JSON数据
        backup_data = json.loads(backup_file.read().decode('utf-8'))
        
        # 验证备份文件格式
        if 'transactions' not in backup_data or 'budgets' not in backup_data:
            messages.error(request, '无效的备份文件格式')
            return redirect('backup_restore')
        
        # 如果选择了清除现有数据
        if request.POST.get('clear_existing') == 'yes':
            Transaction.objects.all().delete()
            Budget.objects.all().delete()
        
        # 恢复交易记录
        for t_data in backup_data['transactions']:
            Transaction.objects.create(
                transaction_date=datetime.fromisoformat(t_data['transaction_date']),
                amount=t_data['amount'],
                category_code=t_data['category_code'],
                description=t_data['description'],
                payment_method=t_data['payment_method'],
                order_number=t_data.get('order_number', ''),
                tags=t_data.get('tags', ''),
                location=t_data.get('location', ''),
                is_recurring=t_data.get('is_recurring', False),
                notes=t_data.get('notes', ''),
            )
        
        # 恢复预算
        for b_data in backup_data['budgets']:
            Budget.objects.create(
                category_code=b_data['category_code'],
                amount=b_data['amount'],
                period=b_data['period'],
                start_date=datetime.fromisoformat(b_data['start_date']),
                end_date=datetime.fromisoformat(b_data['end_date']) if b_data['end_date'] else None,
            )
        
        messages.success(request, f'成功恢复数据！共恢复{len(backup_data["transactions"])}条交易记录和{len(backup_data["budgets"])}条预算记录。')
        
    except json.JSONDecodeError:
        messages.error(request, '无法解析备份文件，请确保文件格式正确')
    except Exception as e:
        messages.error(request, f'恢复数据时出错: {str(e)}')

    return redirect('backup_restore')


def monthly_report_list(request):
    """月度报告列表"""
    reports = MonthlyReport.objects.all()
    return render(request, 'monthly_report_list.html', {
        'reports': reports
    })


def generate_report_view(request):
    """手动生成指定月份报告的视图"""
    from .reports import generate_monthly_report, send_report_email
    from django.conf import settings
    from datetime import date

    year = request.GET.get('year')
    month = request.GET.get('month')

    try:
        year = int(year) if year else None
    except ValueError:
        year = None

    try:
        month = int(month) if month else None
    except ValueError:
        month = None

    if year is None or month is None:
        today = date.today()
        if today.month == 1:
            year = today.year - 1
            month = 12
        else:
            year = today.year
            month = today.month - 1

    try:
        report = generate_monthly_report(year, month, force=True)
        messages.success(
            request,
            f"{report.year_month} 报告已生成！收入 ¥{report.report_data['summary']['total_income']:.2f}，"
            f"支出 ¥{report.report_data['summary']['total_expense']:.2f}"
        )

        # 尝试发送邮件
        if settings.REPORT_EMAIL_TO:
            base_url = request.build_absolute_uri('/').rstrip('/')
            email_success = send_report_email(report, base_url=base_url)
            if email_success:
                messages.success(request, '报告邮件已发送！')
            else:
                messages.warning(request, '报告已生成，但邮件发送失败，请检查邮箱配置。')
        else:
            messages.info(request, '报告已生成（未配置邮件收件人，跳过邮件发送）。')

    except Exception as e:
        messages.error(request, f'报告生成失败：{e}')

    return redirect('report_list')


def send_report_email_view(request, year, month):
    """手动发送报告邮件的视图"""
    from .reports import send_report_email
    from django.conf import settings

    year_month = f"{year}-{month:02d}"
    report = get_object_or_404(MonthlyReport, year_month=year_month)

    if not settings.REPORT_EMAIL_TO:
        messages.warning(request, '未配置邮件收件人，请在环境变量中设置 REPORT_EMAIL_TO。')
        return redirect('report_detail', year=year, month=month)

    try:
        base_url = request.build_absolute_uri('/').rstrip('/')
        success = send_report_email(report, base_url=base_url)
        if success:
            messages.success(request, f'{year_month} 报告邮件已发送！')
        else:
            messages.error(request, '邮件发送失败，请检查 SMTP 配置。')
    except Exception as e:
        messages.error(request, f'邮件发送失败：{e}')

    return redirect('report_detail', year=year, month=month)


def monthly_report_detail(request, year, month):
    """月度报告详情"""
    year_month = f"{year}-{month:02d}"
    report = get_object_or_404(MonthlyReport, year_month=year_month)

    report_data = report.report_data
    summary = report_data.get('summary', {})
    mom = report_data.get('month_over_month', {})
    category_breakdown = report_data.get('category_breakdown', [])
    budget_analysis = report_data.get('budget_analysis', [])
    suggestions = report_data.get('suggestions', {})
    chart_data = report_data.get('chart_data', {})

    # 判断是否有足够历史数据（至少2个月）
    has_history = mom.get('prev_count', 0) > 0

    # 计算储蓄率（避免在模板中使用不存在的过滤器）
    savings_rate = 0
    if summary.get('total_income', 0) > 0:
        savings_rate = round((summary['balance'] / summary['total_income']) * 100, 1)

    return render(request, 'monthly_report_detail.html', {
        'report': report,
        'summary': summary,
        'mom': mom,
        'category_breakdown': category_breakdown,
        'budget_analysis': budget_analysis,
        'suggestions': suggestions,
        'chart_data_json': json.dumps(chart_data),
        'has_history': has_history,
        'savings_rate': savings_rate,
    })
