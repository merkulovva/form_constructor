from django import template
import json

register = template.Library()


@register.filter
def get_item(dictionary, key):
    """Получает значение из словаря по ключу"""
    if dictionary is None:
        return None
    return dictionary.get(key)


@register.filter
def get_initial_value(answer_data):
    """Извлекает начальное значение из сохраненных данных ответа"""
    if not answer_data or not isinstance(answer_data, list) or len(answer_data) == 0:
        return None

    first_item = answer_data[0]
    answer = first_item.get('answer')

    if isinstance(answer, list) and len(answer_data) > 1:
        return [item.get('answer') for item in answer_data if item.get('answer')]

    if len(answer_data) > 1 and all('order' in item for item in answer_data):
        return [item.get('answer') for item in sorted(answer_data, key=lambda x: x.get('order', 0))]

    return answer


@register.filter
def get_choices(answer_data):
    """Извлекает список выбранных вариантов для choice вопроса"""
    if not answer_data or not isinstance(answer_data, list):
        return []

    return [item.get('answer', '') for item in answer_data if item.get('answer')]


@register.filter
def get_ranking_items(answer_data):
    """Извлекает элементы ранжирования с порядком"""
    if not answer_data or not isinstance(answer_data, list):
        return []

    return sorted([item for item in answer_data if item.get('answer')], key=lambda x: x.get('order', 0))


@register.filter
def get_matrix_data(answer_data):
    """Преобразует данные матрицы в удобный формат"""
    if not answer_data or not isinstance(answer_data, list):
        return {}

    result = {}
    for item in answer_data:
        if item.get('row') and item.get('column'):
            key = f"{item.get('row')}_{item.get('column')}"
            result[key] = item.get('answer', '')
    return result


@register.filter
def get_file_info(answer_data):
    """Извлекает информацию о файле из ответа"""
    if not answer_data or not isinstance(answer_data, list) or len(answer_data) == 0:
        return None

    first_item = answer_data[0]
    file_info = first_item.get('answer', {})

    if isinstance(file_info, dict) and file_info.get('path'):
        return file_info
    return None


@register.filter
def to_json(value):
    """Преобразует значение в JSON строку"""
    if value is None:
        return 'null'
    try:
        return json.dumps(value, ensure_ascii=False)
    except:
        return str(value)


@register.filter
def get_question_type_display(question_type):
    """Возвращает читаемое название типа вопроса"""
    type_names = {
        'text': 'Текстовое поле',
        'choice': 'Выбор варианта',
        'numeric': 'Числовое значение',
        'datetime': 'Дата/Время',
        'file': 'Загрузка файла',
        'ranking': 'Ранжирование',
        'matrix': 'Матрица',
        'static': 'Информационный блок'
    }
    return type_names.get(question_type, question_type)


@register.filter
def get_scale_value(answer_data):
    """Извлекает значение шкалы из ответа"""
    if not answer_data or not isinstance(answer_data, list) or len(answer_data) == 0:
        return None
    return answer_data[0].get('answer')


@register.filter
def is_answered(answer_data):
    """Проверяет, есть ли ответ"""
    if not answer_data:
        return False
    if isinstance(answer_data, list) and len(answer_data) > 0:
        for item in answer_data:
            if item.get('answer'):
                return True
    return bool(answer_data)
