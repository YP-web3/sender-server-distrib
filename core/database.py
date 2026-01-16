# Что делает: Управляет подключением к MySQL,
# получает адреса для рассылки, обновляет статусы отправки.
import mysql.connector
from mysql.connector import Error
import os
from dotenv import load_dotenv

# Загружаем настройки из .env файла
load_dotenv('/opt/email_sender/config/.env')


class Database:
    def __init__(self):
        self.host = os.getenv('DB_HOST')
        self.user = os.getenv('DB_USER')
        self.password = os.getenv('DB_PASSWORD')
        self.database = os.getenv('DB_NAME')
        self.connection = None

    def connect(self):
        """Подключение к MySQL базе данных"""
        try:
            self.connection = mysql.connector.connect(
                host=self.host,
                user=self.user,
                password=self.password,
                database=self.database
            )
            return True
        except Error as e:
            print(f"Ошибка подключения к базе данных: {e}")
            return False

    def get_emails_for_campaign(self, limit=100, is_progrev='1', exclude_flag='0'):
        """Получение списка email для рассылки"""
        if not self.connection:
            if not self.connect():
                return []

        cursor = self.connection.cursor(dictionary=True)
        query = """
        SELECT email, email_alias 
        FROM emails_list 
        WHERE is_progrev = %s 
          AND exclude = %s 
        ORDER BY last_send ASC 
        LIMIT %s
        """

        try:
            cursor.execute(query, (is_progrev, exclude_flag, limit))
            return cursor.fetchall()
        except Error as e:
            print(f"Ошибка при получении email-адресов: {e}")
            return []
        finally:
            cursor.close()

    def update_sent_time(self, email_alias):
        """Обновление времени последней отправки для email"""
        if not self.connection:
            return False

        cursor = self.connection.cursor()
        query = "UPDATE emails_list SET last_send = CURDATE() WHERE email_alias = %s"

        try:
            cursor.execute(query, (email_alias,))
            self.connection.commit()
            return True
        except Error as e:
            print(f"Ошибка при обновлении времени отправки: {e}")
            return False
        finally:
            cursor.close()

    def close(self):
        """Закрытие соединения с базой"""
        if self.connection and self.connection.is_connected():
            self.connection.close()