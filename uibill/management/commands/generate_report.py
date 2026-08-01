from django.core.management.base import BaseCommand
from uibill.reports import generate_monthly_report, send_report_email
from django.conf import settings


class Command(BaseCommand):
    help = '生成指定月份的财务报告'

    def add_arguments(self, parser):
        parser.add_argument(
            '--year',
            type=int,
            help='指定年份（默认：去年）',
        )
        parser.add_argument(
            '--month',
            type=int,
            help='指定月份（默认：上月）',
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='强制重新生成已有报告',
        )
        parser.add_argument(
            '--email',
            action='store_true',
            help='生成后发送邮件',
        )

    def handle(self, *args, **options):
        from datetime import date

        year = options.get('year')
        month = options.get('month')
        force = options.get('force', False)
        send_email = options.get('email', False)

        if year is None or month is None:
            today = date.today()
            if today.month == 1:
                year = today.year - 1
                month = 12
            else:
                year = today.year
                month = today.month - 1

        self.stdout.write(f"正在生成 {year}-{month:02d} 的财务报告...")

        report = generate_monthly_report(year, month, force=force)

        self.stdout.write(
            self.style.SUCCESS(
                f"报告生成成功！收支概况："
                f"收入 ¥{report.report_data['summary']['total_income']:.2f}，"
                f"支出 ¥{report.report_data['summary']['total_expense']:.2f}，"
                f"结余 ¥{report.report_data['summary']['balance']:.2f}"
            )
        )

        # 显示建议摘要
        suggestions = report.report_data.get('suggestions', {})
        inc_count = len(suggestions.get('increase', []))
        dec_count = len(suggestions.get('decrease', []))
        good_count = len(suggestions.get('good_habits', []))

        self.stdout.write(f"智能建议：{inc_count} 条增加提醒，{dec_count} 条节约建议，{good_count} 条良好习惯")

        if send_email:
            base_url = f"http://{settings.ALLOWED_HOSTS[0] if settings.ALLOWED_HOSTS else '127.0.0.1'}"
            success = send_report_email(report, base_url=base_url)
            if success:
                self.stdout.write(self.style.SUCCESS("邮件发送成功！"))
            else:
                self.stdout.write(self.style.WARNING("邮件发送失败，请检查邮箱配置。"))
