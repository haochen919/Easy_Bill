"""
定时任务入口 - 每月1号自动生成上月报告并发送邮件
"""
from uibill.reports import generate_monthly_report, send_report_email
from django.conf import settings
from datetime import date


def generate_monthly_report_cron():
    """
    django-crontab 定时任务入口
    每月1号 00:01 执行，生成上个月的财务报告
    """
    today = date.today()

    # 计算上个月
    if today.month == 1:
        year = today.year - 1
        month = 12
    else:
        year = today.year
        month = today.month - 1

    print(f"[CRON] 开始生成 {year}-{month:02d} 财务报告...")

    try:
        report = generate_monthly_report(year, month)
        print(f"[CRON] 报告生成成功: {report.year_month}")

        # 尝试发送邮件
        base_url = f"http://{settings.ALLOWED_HOSTS[0] if settings.ALLOWED_HOSTS else '127.0.0.1'}"
        email_success = send_report_email(report, base_url=base_url)
        if email_success:
            print(f"[CRON] 邮件发送成功")
        else:
            print(f"[CRON] 邮件发送失败或未配置邮箱")

    except Exception as e:
        print(f"[CRON] 报告生成失败: {e}")
        raise
