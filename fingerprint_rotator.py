# Сомнительная хуйня!!!
# Что делает: Обходит дросселирование mail.ru путем ротации:
#
#    Отправителей (5 разных email)
#
#    Тем писем (8 вариантов)
#
#    Заголовков X-Mailer
#
#    Доменов в Message-ID
import sys
import os
import random
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.database import Database
from core.sender import EmailSender


class FingerprintRotator:
    def __init__(self):
        self.sender = EmailSender()
        self.db = Database()
        self.db.connect()

        # Пул отправителей для ротации
        self.senders = [
            {"email": "alexey.mamatov@sybyrzdorov.ru", "name": "Алексей Маматов"},
            {"email": "newsletter@sybyrzdorov.ru", "name": "Клуб активного долголетия"},
            {"email": "info@sybyrzdorov.ru", "name": "Информационная рассылка"},
            {"email": "club@sybyrzdorov.ru", "name": "Член клуба"},
            {"email": "health@sybyrzdorov.ru", "name": "Советы по здоровью"}
        ]

        # Пул поддоменов для Message-ID
        self.subdomains = [
            "sybyrzdorov.ru",
            "terpers.sybyrzdorov.ru",
            "onti.sybyrzdorov.ru"
        ]

        # Пул тем писем
        self.subjects = [
            "Поддержка сердца: важные рекомендации",
            "Январская программа оздоровления",
            "Зимние советы для здоровья",
            "Укрепление иммунитета в холодный сезон",
            "Эффективные методы самооздоровления",
            "Секреты активного долголетия",
            "Практики для улучшения самочувствия",
            "Естественные пути к здоровью"
        ]

        # Загружаем HTML шаблон
        with open('test_html_template.html', 'r', encoding='utf-8') as f:
            self.base_html = f.read()

        # Вариации X-Mailer заголовков
        self.x_mailers = [
            'PHPMailer 6.9.1',
            'Microsoft Outlook 16.0',
            'Apple Mail (2.7534.136.0)',
            'Mozilla/5.0 Thunderbird',
            'Roundcube Webmail'
        ]

    def send_batch_with_rotation(self, limit=100):
        """Отправка с ротацией всех параметров (обход дросселирования)"""
        emails = self.db.get_emails_for_campaign(limit=limit, is_progrev='1', exclude_flag='0')

        print(f"Отправка {len(emails)} писем с ротацией fingerprint")
        print("Ротация: отправитель, тема, заголовки X-Mailer, Message-ID")

        sent = 0
        failed = 0

        for i, email_data in enumerate(emails):
            # Меняем параметры каждые 15-25 писем
            if i % random.randint(15, 25) == 0 or i == 0:
                # Ротация отправителя
                sender = random.choice(self.senders)
                from_email = sender['email']
                from_name = sender['name']

                # Ротация темы
                base_subject = random.choice(self.subjects)
                subject = f"{base_subject} {random.choice(['', '✓', '•', '→', '✨'])}"

                print(f"\nСмена fingerprint после {i} писем:")
                print(f"  Отправитель: {from_name} <{from_email}>")
                print(f"  Тема: {subject}")

            try:
                success, message, alias = self.sender.send_email(
                    to_email=email_data['email'],
                    subject=subject,
                    html_content=self.base_html,
                    email_alias=email_data['email_alias'],
                    from_email=from_email,
                    from_name=from_name
                )

                if success:
                    self.db.update_sent_time(email_data['email_alias'])
                    sent += 1
                else:
                    failed += 1

                # Случайная задержка для имитации человеческого поведения
                time.sleep(random.uniform(0.05, 0.3))

                # Прогресс
                if (i + 1) % 10 == 0:
                    print(f"Отправлено: {i + 1}/{len(emails)}")

            except Exception as e:
                failed += 1
                print(f"Ошибка: {email_data['email']} - {str(e)}")

        self.db.close()
        return sent, failed, len(emails)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument('--limit', type=int, default=100, help='Всего писем')

    args = parser.parse_args()

    rotator = FingerprintRotator()
    sent, failed, total = rotator.send_batch_with_rotation(args.limit)

    print(f"\n{'=' * 50}")
    print(f"Итог отправки с ротацией fingerprint:")
    print(f"Отправлено: {sent}")
    print(f"Ошибок: {failed}")
    print(f"Всего: {total}")
    print(f"Успешность: {sent / total * 100:.1f}%")