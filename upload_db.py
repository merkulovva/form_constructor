import os
import sys
import django


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BASE_DIR)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'form_constructor.settings')

django.setup()

from forms.models import (
    Types,
    Templates,
    Settings,
    TypeSettings,
    Questions,
    QuestionSettings
)


def create_types():
    types_data = [
        (1, 'Статический текст', 'static'),
        (2, 'Текстовое поле', 'text'),
        (3, 'Выбор', 'choice'),
        (4, 'Число', 'numeric'),
        (5, 'Дата/Время', 'datetime'),
        (6, 'Файл', 'file'),
        (7, 'Матрица', 'matrix'),
        (8, 'Ранжирование', 'ranking'),
    ]

    for id, name, name_slug in types_data:
        obj, created = Types.objects.get_or_create(
            id=id,
            defaults={'name': name, 'name_slug': name_slug}
        )
        if created:
            print(f"  Создан тип: {name}")


def create_templates():
    templates_data = [
        (1, 'Пустой шаблон'),
        (2, 'Шаблон обратной связи'),
        (3, 'Шаблон опроса удовлетворенности'),
        (4, 'Шаблон анкетирования'),
        (5, 'Шаблон голосования'),
    ]

    for id, name in templates_data:
        obj, created = Templates.objects.get_or_create(
            id=id,
            defaults={'name': name}
        )
        if created:
            print(f"  Создан шаблон: {name}")


def create_settings():
    settings_data = [
        (1, 'text', ''),
        (2, 'is_required', 'true'),
        (3, 'attachment', 'false'),
        (4, 'view_type', '1'),
        (5, 'variant_point', '[]'),
        (6, 'column', '[]'),
        (7, 'row', '[]'),
        (8, 'min', '0'),
        (9, 'max', '100'),
        (10, 'left_label', ''),
        (11, 'right_label', ''),
        (14, 'integer_only', 'true'),
        (15, 'correct_answers', ''),
        (16, 'text_correct', ''),
    ]

    for id, name, default_value in settings_data:
        obj, created = Settings.objects.get_or_create(
            id=id,
            defaults={'name': name, 'default_value': default_value}
        )
        if created:
            print(f"  Создана настройка: {name}")


def create_type_settings():
    type_settings_data = [
        (1, 1, 1), (2, 1, 2), (3, 2, 2), (4, 4, 2), (5, 3, 2),
        (6, 1, 3), (7, 2, 3), (8, 5, 3), (9, 4, 3), (10, 3, 3),
        (11, 1, 4), (12, 2, 4), (13, 4, 4), (14, 5, 4), (15, 10, 4),
        (16, 11, 4), (19, 14, 4), (20, 8, 4), (21, 9, 4), (22, 3, 4),
        (23, 1, 5), (24, 2, 5), (25, 4, 5), (26, 5, 5), (27, 3, 5),
        (28, 1, 6), (29, 2, 6), (30, 4, 6), (31, 3, 6),
        (32, 1, 7), (33, 2, 7), (34, 4, 7), (35, 6, 7), (36, 7, 7),
        (37, 5, 7), (38, 3, 7),
        (39, 1, 8), (40, 2, 8), (41, 5, 8), (42, 3, 8),
    ]

    for id, setting_id, type_id in type_settings_data:
        setting = Settings.objects.get(id=setting_id)
        type_obj = Types.objects.get(id=type_id)
        obj, created = TypeSettings.objects.get_or_create(
            id=id,
            defaults={'setting': setting, 'type': type_obj}
        )


def create_questions_for_templates():
    questions_data = [
        (1, 1, 2, None, 2),
        (2, 2, 2, None, 2),
        (3, 3, 2, None, 3),
        (4, 4, 2, None, 2),
        (5, 5, 2, None, 2),
        (6, 1, 3, None, 3),
        (7, 2, 3, None, 4),
        (8, 3, 3, None, 7),
        (9, 4, 3, None, 8),
        (10, 5, 3, None, 3),
        (11, 1, 4, None, 1),
        (12, 2, 4, None, 2),
        (13, 3, 4, None, 3),
        (14, 4, 4, None, 5),
        (15, 5, 4, None, 2),
        (16, 6, 4, None, 2),
        (17, 7, 4, None, 1),
        (18, 8, 4, None, 3),
        (19, 9, 4, None, 2),
        (20, 10, 4, None, 2),
        (21, 11, 4, None, 1),
        (22, 12, 4, None, 2),
        (23, 13, 4, None, 2),
        (24, 14, 4, None, 2),
        (25, 1, 5, None, 1),
        (26, 2, 5, None, 3),
        (27, 3, 5, None, 3),
        (28, 4, 5, None, 8),
        (29, 5, 5, None, 2),
    ]

    for id, order, template_id, form_id, type_id in questions_data:
        template = Templates.objects.get(id=template_id)
        type_obj = Types.objects.get(id=type_id)
        obj, created = Questions.objects.get_or_create(
            id=id,
            defaults={
                'order': order,
                'template': template,
                'form': None,
                'type': type_obj
            }
        )


def create_question_settings():
    question_settings_data = [
        (1, 'Как вас зовут?', 1, 1),
        (2, 'false', 1, 2),
        (3, '1', 1, 4),
        (4, 'false', 1, 3),
        (5, 'Ваш email для обратной связи', 2, 1),
        (6, 'false', 2, 2),
        (7, '1', 2, 4),
        (8, 'false', 2, 3),
        (9, 'Как вы оцениваете нашу работу?', 3, 1),
        (10, 'true', 3, 2),
        (11, '2', 3, 4),
        (12, '[{"order": 1, "text": "Отлично", "points": 5}, {"order": 2, "text": "Хорошо", "points": 4}, {"order": 3, "text": "Удовлетворительно", "points": 3}, {"order": 4, "text": "Плохо", "points": 2}, {"order": 5, "text": "Ужасно", "points": 1}]', 3, 5),
        (13, 'false', 3, 3),
        (14, 'Что вам понравилось больше всего?', 4, 1),
        (15, 'false', 4, 2),
        (16, '2', 4, 4),
        (17, 'false', 4, 3),
        (18, 'Что можно улучшить?', 5, 1),
        (19, 'false', 5, 2),
        (20, '2', 5, 4),
        (21, 'false', 5, 3),
        (22, 'Как часто вы пользуетесь нашими услугами?', 6, 1),
        (23, 'true', 6, 2),
        (24, '1', 6, 4),
        (25, '[{"order": 1, "text": "Ежедневно", "points": 5}, {"order": 2, "text": "Несколько раз в неделю", "points": 4}, {"order": 3, "text": "Несколько раз в месяц", "points": 3}, {"order": 4, "text": "Редко", "points": 2}, {"order": 5, "text": "Впервые", "points": 1}]', 6, 5),
        (26, 'false', 6, 3),
        (27, 'Оцените общую удовлетворенность от 1 до 10', 7, 1),
        (28, 'true', 7, 2),
        (29, '2', 7, 4),
        (30, '1', 7, 8),
        (31, '10', 7, 9),
        (32, 'Совсем не доволен', 7, 10),
        (33, 'Полностью доволен', 7, 11),
        (36, 'true', 7, 14),
        (37, 'false', 7, 3),
        (38, 'Оцените следующие аспекты нашей работы', 8, 1),
        (39, 'true', 8, 2),
        (40, '1', 8, 4),
        (41, '[{"order": 1, "text": "Отлично"}, {"order": 2, "text": "Хорошо"}, {"order": 3, "text": "Удовлетворительно"}, {"order": 4, "text": "Плохо"}]', 8, 6),
        (42, '[{"order": 1, "text": "Качество обслуживания"}, {"order": 2, "text": "Скорость работы"}, {"order": 3, "text": "Цена"}, {"order": 4, "text": "Удобство использования"}]', 8, 7),
        (43, 'false', 8, 3),
        (44, 'Расставьте приоритеты (1 - самый важный)', 9, 1),
        (45, 'true', 9, 2),
        (46, '[{"order": 1, "text": "Качество", "points": 0}, {"order": 2, "text": "Цена", "points": 0}, {"order": 3, "text": "Скорость", "points": 0}, {"order": 4, "text": "Поддержка", "points": 0}]', 9, 5),
        (47, 'false', 9, 3),
        (48, 'Порекомендуете ли вы нас друзьям?', 10, 1),
        (49, 'true', 10, 2),
        (50, '1', 10, 4),
        (51, '[{"order": 1, "text": "Обязательно порекомендую", "points": 10}, {"order": 2, "text": "Скорее да, чем нет", "points": 7}, {"order": 3, "text": "Затрудняюсь ответить", "points": 4}, {"order": 4, "text": "Скорее нет", "points": 2}, {"order": 5, "text": "Точно не порекомендую", "points": 0}]', 10, 5),
        (52, 'false', 10, 3),
        (53, 'ЛИЧНАЯ ИНФОРМАЦИЯ', 11, 1),
        (54, 'Фамилия, имя, отчество', 12, 1),
        (55, 'true', 12, 2),
        (56, '1', 12, 4),
        (57, 'false', 12, 3),
        (58, 'Пол', 13, 1),
        (59, 'true', 13, 2),
        (60, '1', 13, 4),
        (61, '[{"order": 1, "text": "Мужской", "points": 0}, {"order": 2, "text": "Женский", "points": 0}]', 13, 5),
        (62, 'false', 13, 3),
        (63, 'Дата рождения', 14, 1),
        (64, 'true', 14, 2),
        (65, '1', 14, 4),
        (66, 'false', 14, 3),
        (67, 'Место рождения', 15, 1),
        (68, 'false', 15, 2),
        (69, '1', 15, 4),
        (70, 'false', 15, 3),
        (71, 'Гражданство', 16, 1),
        (72, 'true', 16, 2),
        (73, '1', 16, 4),
        (74, 'false', 16, 3),
        (75, 'ОБРАЗОВАНИЕ И РАБОТА', 17, 1),
        (76, 'Уровень образования', 18, 1),
        (77, 'true', 18, 2),
        (78, '1', 18, 4),
        (79, '[{"order": 1, "text": "Неполное среднее", "points": 0}, {"order": 2, "text": "Среднее общее", "points": 0}, {"order": 3, "text": "Среднее профессиональное", "points": 0}, {"order": 4, "text": "Неполное высшее", "points": 0}, {"order": 5, "text": "Высшее (бакалавриат)", "points": 0}, {"order": 6, "text": "Высшее (магистратура)", "points": 0}, {"order": 7, "text": "Ученая степень", "points": 0}]', 18, 5),
        (80, 'false', 18, 3),
        (81, 'Место работы/учебы', 19, 1),
        (82, 'false', 19, 2),
        (83, '1', 19, 4),
        (84, 'false', 19, 3),
        (85, 'Должность / Специальность', 20, 1),
        (86, 'false', 20, 2),
        (87, '1', 20, 4),
        (88, 'false', 20, 3),
        (89, 'КОНТАКТНЫЕ ДАННЫЕ', 21, 1),
        (90, 'Адрес проживания', 22, 1),
        (91, 'true', 22, 2),
        (92, '2', 22, 4),
        (93, 'false', 22, 3),
        (94, 'Контактный телефон', 23, 1),
        (95, 'true', 23, 2),
        (96, '1', 23, 4),
        (97, 'false', 23, 3),
        (98, 'Email', 24, 1),
        (99, 'true', 24, 2),
        (100, '1', 24, 4),
        (101, 'false', 24, 3),
        (102, 'ГОЛОСОВАНИЕ', 25, 1),
        (103, 'Выберите кандидата', 26, 1),
        (104, 'true', 26, 2),
        (105, '1', 26, 4),
        (106, '[{"order": 1, "text": "Кандидат А.А. Иванов", "points": 1}, {"order": 2, "text": "Кандидат Б.Б. Петров", "points": 1}, {"order": 3, "text": "Кандидат В.В. Сидоров", "points": 1}, {"order": 4, "text": "Против всех", "points": 0}]', 26, 5),
        (107, 'false', 26, 3),
        (108, 'Выберите несколько вариантов (до 3-х)', 27, 1),
        (109, 'false', 27, 2),
        (110, '2', 27, 4),
        (111, '[{"order": 1, "text": "Вариант 1", "points": 1}, {"order": 2, "text": "Вариант 2", "points": 1}, {"order": 3, "text": "Вариант 3", "points": 1}, {"order": 4, "text": "Вариант 4", "points": 1}, {"order": 5, "text": "Вариант 5", "points": 1}]', 27, 5),
        (112, 'false', 27, 3),
        (113, 'Расставьте кандидатов по предпочтению (1 - лучший)', 28, 1),
        (114, 'true', 28, 2),
        (115, '[{"order": 1, "text": "Иванов А.А.", "points": 0}, {"order": 2, "text": "Петров Б.Б.", "points": 0}, {"order": 3, "text": "Сидоров В.В.", "points": 0}]', 28, 5),
        (116, 'false', 28, 3),
        (117, 'Ваши комментарии и пожелания', 29, 1),
        (118, 'false', 29, 2),
        (119, '2', 29, 4),
        (120, 'false', 29, 3),
    ]

    for id, value, question_id, setting_id in question_settings_data:
        question = Questions.objects.get(id=question_id)
        setting = Settings.objects.get(id=setting_id)
        obj, created = QuestionSettings.objects.get_or_create(
            id=id,
            defaults={
                'value': value,
                'question': question,
                'setting': setting
            }
        )


def populate_database():
    create_types()
    create_templates()
    create_settings()
    create_type_settings()
    create_questions_for_templates()
    create_question_settings()
    print("БД успешно заполнена! :)")


if __name__ == "__main__":
    populate_database()
