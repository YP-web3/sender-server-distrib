#Что делает: Основной класс для создания и отправки писем.
# Включает: Конвертацию HTML в plain text
            #Добавление трекинг-пикселя
            #Правильные заголовки для mail.ru
            #Обработку ошибок SMTP
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.header import Header
from email.utils import formatdate
import base64
import os
import random
import string
import re
import time
from html.parser import HTMLParser
from dotenv import load_dotenv

# Загружаем настройки
load_dotenv('/opt/email_sender/config/.env')


class EmailSender:
    def __init__(self):
        # Настройки из .env файла
        self.smtp_host = os.getenv('SMTP_HOST', 'localhost')
        self.smtp_port = int(os.getenv('SMTP_PORT', 48151))
        self.smtp_user = os.getenv('SMTP_USER')
        self.smtp_password = os.getenv('SMTP_PASSWORD')
        self.from_domain = os.getenv('SMTP_FROM_DOMAIN', 'domen.ru') # ТУТ ДОЛЖЕН БЫТЬ РЕАЛЬНЫЙ ДОМЕН!!!
        self.tracking_domain = os.getenv('TRACKING_DOMAIN')
        self.tracking_pixel = os.getenv('TRACKING_PIXEL')
        self.unsubscribe_page = os.getenv('UNSUBSCRIBE_PAGE')

    def generate_random_alias(self, length=24):
        """Генерация случайного alias для трекинга"""
        characters = string.ascii_letters + string.digits
        return ''.join(random.choice(characters) for _ in range(length))

    def _html_to_plain_text(self, html):
        """Конвертация HTML в чистый текст (для multipart писем)"""

        class HTMLFilter(HTMLParser):
            def __init__(self):
                super().__init__()
                self.text = []
                self.in_anchor = False
                self.current_href = ""

            def handle_starttag(self, tag, attrs):
                if tag == 'br':
                    self.text.append('\n')
                elif tag in ['p', 'div']:
                    self.text.append('\n')
                elif tag in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
                    self.text.append('\n\n')
                elif tag == 'li':
                    self.text.append('\n• ')
                elif tag in ['ul', 'ol']:
                    self.text.append('\n')
                elif tag == 'hr':
                    self.text.append('\n' + '-' * 50 + '\n')
                elif tag == 'a':
                    self.in_anchor = True
                    href = ''
                    for attr, value in attrs:
                        if attr == 'href': href = value
                    self.current_href = href
                    self.text.append('[')

            def handle_endtag(self, tag):
                if tag in ['p', 'div', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
                    self.text.append('\n')
                elif tag in ['ul', 'ol']:
                    self.text.append('\n')
                elif tag == 'a':
                    self.in_anchor = False
                    if self.current_href:
                        self.text.append(f']({self.current_href})')
                    else:
                        self.text.append(']')
                    self.current_href = ""

            def handle_data(self, data):
                cleaned = re.sub(r'\s+', ' ', data.strip())
                if cleaned:
                    if self.text and not self.text[-1].endswith(('\n', '[', '• ', '- ')):
                        self.text.append(' ')
                    self.text.append(cleaned)

        try:
            # Удаляем комментарии, стили, скрипты
            html = re.sub(r'<!--.*?-->', '', html, flags=re.DOTALL)
            html = re.sub(r'<style.*?>.*?</style>', '', html, flags=re.DOTALL | re.IGNORECASE)
            html = re.sub(r'<script.*?>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)

            parser = HTMLFilter()
            parser.feed(html)
            parser.close()

            result = ''.join(parser.text)
            result = re.sub(r'\n\s*\n\s*\n+', '\n\n', result)
            result = re.sub(r'[ \t]+\n', '\n', result)
            result = re.sub(r'\n[ \t]+', '\n', result)

            lines = [line.strip() for line in result.split('\n')]
            return '\n'.join(lines).strip()

        except Exception as e:
            print(f"Ошибка преобразования HTML: {e}")
            result = re.sub(r'<[^>]+>', ' ', html)
            result = re.sub(r'\s+', ' ', result)
            return result.strip()

    def create_email(self, to_email, email_alias, subject, html_content,
                     from_email=None, from_name=None):
        """Создание MIME письма со всеми необходимыми заголовками"""
        if not from_email: from_email = f"newsletter@{self.from_domain}"
        if not from_name: from_name = "Клуб активного долголетия"

        # Кодируем тему в base64 для поддержки кириллицы
        encoded_subject = f"=?UTF-8?B?{base64.b64encode(subject.encode('utf-8')).decode('ascii')}?="

        # Генерируем URL для трекинга и отписки
        pixel_url = f"https://{self.tracking_domain}/{self.tracking_pixel}?{email_alias}"
        unsubscribe_url = f"https://{self.tracking_domain}/{self.unsubscribe_page}?{email_alias}"

        # Добавляем трекинг-пиксель и ссылку отписки к контенту
        pixel_html = f'<img width="1" height="1" src="{pixel_url}" alt="">'
        unsubscribe_html = f'<hr><a href="{unsubscribe_url}">Отменить подписку</a>'
        full_html = pixel_html + html_content + unsubscribe_html

        # Конвертируем HTML в plain text
        plain_text = self._html_to_plain_text(full_html)

        # Создаем multipart сообщение
        msg = MIMEMultipart('alternative')

        # 🔥 КРИТИЧЕСКИЕ ЗАГОЛОВКИ (фикс для доставки mail.ru)
        msg['X-Mailer'] = 'PHPMailer 6.9.1 (https://github.com/PHPMailer/PHPMailer)'
        msg_id = f'<{int(time.time())}.{random.randint(10000, 99999)}.{email_alias}@sybyrzdorov.ru>'
        msg['Message-ID'] = msg_id
        msg['Date'] = formatdate(localtime=True)
        msg['Content-Transfer-Encoding'] = 'base64'

        # Основные заголовки
        msg['Subject'] = encoded_subject
        msg['From'] = f"{Header(from_name, 'utf-8').encode()} <{from_email}>"
        msg['To'] = to_email
        msg['Reply-To'] = from_email
        msg['Precedence'] = 'bulk'
        msg['List-Unsubscribe'] = f'<{unsubscribe_url}>'

        # Boundary для multipart
        boundary = f"==============={int(time.time())}{random.randint(1000, 9999)}=="
        msg.set_type(f'multipart/alternative; boundary="{boundary}"')

        # Текстовая версия
        text_part = MIMEText(plain_text, 'plain', 'utf-8')
        text_part.set_charset('utf-8')
        text_part.replace_header('Content-Transfer-Encoding', 'base64')
        msg.attach(text_part)

        # HTML версия
        html_part = MIMEText(full_html, 'html', 'utf-8')
        html_part.set_charset('utf-8')
        html_part.replace_header('Content-Transfer-Encoding', 'base64')
        msg.attach(html_part)

        return msg.as_string()

    def send_email(self, to_email, subject, html_content, email_alias=None,
                   from_email=None, from_name=None):
        """Отправка одного письма через PMTA"""
        try:
            if email_alias is None:
                email_alias = self.generate_random_alias()

            # Создаем письмо
            message = self.create_email(to_email, email_alias, subject,
                                        html_content, from_email, from_name)

            # Отправляем через PMTA
            with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=30) as server:
                server.login(self.smtp_user, self.smp_password)
                server.sendmail(
                    from_email or f"newsletter@{self.from_domain}",
                    to_email,
                    message
                )

            return True, "Отправлено", email_alias

        except smtplib.SMTPException as e:
            return False, f"SMTP ошибка: {str(e)}", None
        except Exception as e:
            return False, f"Общая ошибка: {str(e)}", None