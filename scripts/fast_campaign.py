# Что делает: Командный интерфейс для запуска рассылок:
#
#     Парсит аргументы командной строки
#
#     Загружает HTML шаблон
#
#     Запускает воркер с указанными параметрами
#
#     Выводит статистику
import sys
import os

# Добавляем путь к проекту
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import argparse
from jobs.fast_campaign_worker import FastCampaignWorker

def read_html_template(filepath):
    """Чтение HTML шаблона из файла"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        print(f"Ошибка чтения файла {filepath}: {e}")
        sys.exit(1)

def main():
    parser = argparse.ArgumentParser(description='Запуск быстрой email рассылки')
    parser.add_argument('--subject', required=True, help='Тема письма')
    parser.add_argument('--html-file', help='Файл с HTML содержимым')
    parser.add_argument('--html-content', help='HTML содержимое напрямую')
    parser.add_argument('--limit', type=int, default=100, help='Лимит писем')
    parser.add_argument('--threads', type=int, default=15, help='Количество потоков (рекомендуется 15-20)')
    parser.add_argument('--batch', type=int, default=20, help='Размер батча (рекомендуется 20)')
    parser.add_argument('--from-email', default='newsletter@sybyrzdorov.ru')
    parser.add_argument('--from-name', default='Клуб активного долголетия')
    parser.add_argument('--progrev', choices=['0', '1'], default='1',
                       help='Тип базы: 1 - прогревочная, 0 - основная')

    args = parser.parse_args()

    # Получаем HTML содержимое
    if args.html_file:
        html_content = read_html_template(args.html_file)
    elif args.html_content:
        html_content = args.html_content
    else:
        print("Укажите либо --html-file, либо --html-content")
        sys.exit(1)

    # Создаем и запускаем оптимизированный воркер
    worker = FastCampaignWorker(max_workers=args.threads, batch_size=args.batch)

    print(f"Запуск БЫСТРОЙ рассылки:")
    print(f"  Тема: {args.subject}")
    print(f"  Лимит: {args.limit} писем")
    print(f"  Потоков: {args.threads}")
    print(f"  Батч: {args.batch}")
    print(f"  Тип базы: {'прогревочная' if args.progrev == '1' else 'основная'}")
    print("=" * 50)

    stats = worker.run_campaign(
        subject=args.subject,
        html_content=html_content,
        email_limit=args.limit,
        from_email=args.from_email,
        from_name=args.from_name,
        is_progrev=args.progrev
    )

    print(f"\nРассылка завершена!")
    print(f"  Отправлено: {stats['sent']}")
    print(f"  Ошибок: {stats['failed']}")
    print(f"  Всего: {stats['total']}")
    print(f"  Время: {stats['end_time'] - stats['start_time']}")
    print(f"  Скорость: {stats['sent'] / max((stats['end_time'] - stats['start_time']).total_seconds(), 0.1):.1f} писем/сек")

if __name__ == "__main__":
    main()