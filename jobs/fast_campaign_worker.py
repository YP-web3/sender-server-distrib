# Многопоточный воркер
import sys
import os

# Добавляем путь к проекту
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import time
import logging
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

from core.database import Database
from core.sender import EmailSender

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/opt/email_sender/logs/fast_campaign.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class FastCampaignWorker:
    def __init__(self, max_workers=10, batch_size=10):
        self.max_workers = max_workers
        self.batch_size = batch_size
        self.sender = EmailSender()
        self.stats = {
            'total': 0,
            'sent': 0,
            'failed': 0,
            'start_time': None,
            'end_time': None
        }
        self._db_local = threading.local()  # Локальное хранилище для БД в каждом потоке

    def get_db(self):
        """Получение соединения с БД для текущего потока"""
        if not hasattr(self._db_local, 'db'):
            self._db_local.db = Database()
            self._db_local.db.connect()
        return self._db_local.db

    def send_single_email(self, email_data, subject, html_content,
                         from_email=None, from_name=None):
        """Отправка одного письма с обработкой ошибок"""
        try:
            # Используем email_alias из базы данных
            success, message, new_alias = self.sender.send_email(
                to_email=email_data['email'],
                subject=subject,
                html_content=html_content,
                email_alias=email_data['email_alias'],  # Используем существующий alias из БД
                from_email=from_email,
                from_name=from_name
            )

            if success:
                # Обновляем время отправки в БД через локальное соединение
                db = self.get_db()
                db.update_sent_time(email_data['email_alias'])
                logger.info(f"Отправлено: {email_data['email']}")
                return True
            else:
                logger.error(f"Ошибка отправки {email_data['email']}: {message}")
                return False

        except Exception as e:
            logger.error(f"Критическая ошибка для {email_data['email']}: {str(e)}")
            return False

    def run_campaign(self, subject, html_content, email_limit=100,
                    from_email=None, from_name=None, is_progrev='1'):
        """Запуск оптимизированной рассылки

        Args:
            is_progrev: '1' - прогревочная база, '0' - основная база
        """
        self.stats['start_time'] = datetime.now()
        logger.info(f"Начало оптимизированной рассылки (is_progrev={is_progrev}): {self.stats['start_time']}")

        # Получаем адреса из базы данных (одно соединение)
        db = Database()
        db.connect()
        emails = db.get_emails_for_campaign(
            limit=email_limit,
            is_progrev=is_progrev,
            exclude_flag='0'  # Только не исключенные адреса
        )
        self.stats['total'] = len(emails)
        db.close()

        if not emails:
            logger.warning("Нет адресов для рассылки")
            return self.stats

        logger.info(f"Найдено {len(emails)} адресов для рассылки")

        # Разбиваем на батчи для лучшего контроля
        batches = [emails[i:i + self.batch_size] for i in range(0, len(emails), self.batch_size)]

        for batch_num, batch in enumerate(batches, 1):
            logger.info(f"Обработка батча {batch_num}/{len(batches)} ({len(batch)} писем)")

            # Многопоточная отправка внутри батча
            with ThreadPoolExecutor(max_workers=min(self.max_workers, len(batch))) as executor:
                futures = {}

                for email_data in batch:
                    # Небольшая задержка между запуском потоков
                    time.sleep(0.01)

                    future = executor.submit(
                        self.send_single_email,
                        email_data,
                        subject,
                        html_content,
                        from_email,
                        from_name
                    )
                    futures[future] = email_data['email']

                # Обработка результатов батча
                for future in as_completed(futures):
                    email = futures[future]
                    try:
                        if future.result():
                            self.stats['sent'] += 1
                        else:
                            self.stats['failed'] += 1
                    except Exception as e:
                        logger.error(f"Ошибка в потоке для {email}: {str(e)}")
                        self.stats['failed'] += 1

            # Пауза между батчами
            if batch_num < len(batches):
                time.sleep(0.5)

        # Завершение
        self.stats['end_time'] = datetime.now()
        duration = self.stats['end_time'] - self.stats['start_time']

        logger.info(f"Рассылка завершена за {duration}")
        logger.info(f"Итог: отправлено {self.stats['sent']}, "
                   f"ошибок {self.stats['failed']}, "
                   f"всего {self.stats['total']}")

        # Закрываем все соединения в потоках
        if hasattr(self._db_local, 'db'):
            self._db_local.db.close()

        return self.stats