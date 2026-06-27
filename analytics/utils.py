import json
import re
import statistics
from collections import Counter
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple
from itertools import combinations
from forms.models import Forms, Questions
from answers.models import Attempts, Answers


def format_time(seconds: float) -> str:
    if seconds is None:
        return "Н/Д"

    if seconds < 60:
        return f"{int(seconds)} сек."
    elif seconds < 3600:
        minutes = int(seconds / 60)
        secs = int(seconds % 60)
        return f"{minutes} мин. {secs} сек."
    else:
        hours = int(seconds / 3600)
        minutes = int((seconds % 3600) / 60)
        return f"{hours} ч. {minutes} мин."


def extract_answer_value(answer_obj) -> Any:
    if isinstance(answer_obj, str):
        raw_value = answer_obj
    elif hasattr(answer_obj, 'value'):
        raw_value = answer_obj.value
    else:
        return None

    if not raw_value:
        return None

    try:
        data = json.loads(raw_value)
        if isinstance(data, list):
            if len(data) == 0:
                return None
            elif len(data) == 1:
                answer = data[0].get('answer')
                return answer if answer and answer.strip() else None
            else:
                if all('order' in item for item in data):
                    sorted_data = sorted(data, key=lambda x: x.get('order', 0))
                    answers = [item.get('answer')
                               for item in sorted_data if item.get('answer')]
                    return answers if answers else None
                else:
                    answers = [item.get('answer')
                               for item in data if item.get('answer')]
                    return answers if answers else None
        return None
    except (json.JSONDecodeError, TypeError, AttributeError):
        return raw_value if raw_value else None


def extract_answer_score(answer_obj) -> int:
    if isinstance(answer_obj, str):
        raw_value = answer_obj
    elif hasattr(answer_obj, 'value'):
        raw_value = answer_obj.value
    else:
        return 0

    if not raw_value:
        return 0

    try:
        data = json.loads(raw_value)
        if isinstance(data, list):
            if len(data) == 0:
                return 0
            total_score = sum(item.get('score', 0) for item in data)
            return total_score
        return 0
    except (json.JSONDecodeError, TypeError, AttributeError):
        return 0


def extract_answer_with_score(answer_obj) -> Tuple[Any, int]:
    return extract_answer_value(answer_obj), extract_answer_score(answer_obj)


def extract_raw_data(answer_obj) -> List[Dict]:
    if isinstance(answer_obj, str):
        raw_value = answer_obj
    elif hasattr(answer_obj, 'value'):
        raw_value = answer_obj.value
    else:
        return []

    if not raw_value:
        return []

    try:
        data = json.loads(raw_value)
        if isinstance(data, list):
            return data
        return []
    except (json.JSONDecodeError, TypeError):
        return []


def extract_flat_answer(answer_obj) -> Any:
    val = extract_answer_value(answer_obj)

    if isinstance(val, list):
        return val[0] if val else None
    return val


def get_question_max_score(question: Questions) -> int:
    settings = question.get_all_settings()
    question_type = question.type.name_slug if question.type else 'text'
    view_type = settings.get('view_type', '1')

    if 'variant_point' in settings:
        try:
            variants = json.loads(settings['variant_point'])
            if isinstance(variants, list):
                if question_type == 'choice' and view_type == '2':
                    return sum(v.get('points', 0) for v in variants if isinstance(v, dict))
                elif question_type == 'ranking':
                    return sum(v.get('points', 0) for v in variants if isinstance(v, dict))
                else:
                    return max((v.get('points', 0) for v in variants if isinstance(v, dict)), default=0)
        except Exception as e:
            pass

    if 'correct_answers' in settings:
        try:
            correct_data = json.loads(settings['correct_answers'])
            if isinstance(correct_data, list):
                if question_type == 'choice' and view_type == '2':
                    return sum(item.get('points', item.get('score', 0)) for item in correct_data)
                elif question_type == 'ranking':
                    return sum(item.get('points', item.get('score', 0)) for item in correct_data)
                else:
                    return max((item.get('points', item.get('score', 0)) for item in correct_data), default=0)
        except:
            pass

    return 0


def pearson_correlation(x: List[float], y: List[float]) -> Optional[float]:
    n = len(x)
    if n != len(y) or n < 3:
        return None

    try:
        mean_x = statistics.mean(x)
        mean_y = statistics.mean(y)

        numerator = sum((xi - mean_x) * (yi - mean_y) for xi, yi in zip(x, y))

        sum_sq_x = sum((xi - mean_x) ** 2 for xi in x)
        sum_sq_y = sum((yi - mean_y) ** 2 for yi in y)

        denominator = (sum_sq_x * sum_sq_y) ** 0.5

        if denominator == 0:
            return None

        return numerator / denominator
    except (ValueError, ZeroDivisionError):
        return None


def interpret_correlation(r: float) -> str:
    r_abs = abs(r)

    if r_abs >= 0.9:
        strength = "очень сильная"
    elif r_abs >= 0.7:
        strength = "сильная"
    elif r_abs >= 0.5:
        strength = "умеренная"
    elif r_abs >= 0.3:
        strength = "слабая"
    else:
        strength = "очень слабая"

    direction = "положительная" if r > 0 else "отрицательная"

    return f"{strength} {direction}"


def create_histogram(values: List[float], min_val: float, max_val: float, bins: int = 10) -> List[Dict]:
    if not values:
        return []

    if max_val == min_val:
        return [{'range': f"{round(min_val, 1)}", 'count': len(values)}]

    epsilon = 0.0001
    bin_width = (max_val - min_val + epsilon) / bins

    histogram = []
    for i in range(bins):
        lower = min_val + i * bin_width
        upper = min_val + (i + 1) * bin_width
        histogram.append({
            'range': f"{round(lower, 1)}–{round(upper, 1)}",
            'count': 0,
            'lower': lower,
            'upper': upper
        })

    for val in values:
        for i, bin_data in enumerate(histogram):
            if bin_data['lower'] <= val < bin_data['upper'] or (i == bins - 1 and val <= bin_data['upper']):
                bin_data['count'] += 1
                break
        else:
            if val <= histogram[0]['lower']:
                histogram[0]['count'] += 1
            elif val >= histogram[-1]['upper']:
                histogram[-1]['count'] += 1

    for bin_data in histogram:
        del bin_data['lower']
        del bin_data['upper']

    return histogram


def extract_keywords(texts: List[str], min_length: int = 3, top_n: int = 20) -> List[Dict]:
    stop_words = {
        'и', 'в', 'во', 'не', 'что', 'он', 'на', 'я', 'с', 'со', 'как', 'а', 'то',
        'все', 'она', 'так', 'его', 'но', 'да', 'ты', 'к', 'у', 'же', 'вы', 'за',
        'бы', 'по', 'только', 'ее', 'мне', 'было', 'вот', 'от', 'меня', 'еще',
        'нет', 'о', 'из', 'ему', 'теперь', 'когда', 'уже', 'них', 'для', 'вас',
        'ни', 'чем', 'или', 'это', 'чтобы', 'мы', 'себя', 'если', 'ли', 'до',
        'при', 'над', 'под', 'также', 'между', 'после', 'без', 'там', 'тут',
        'где', 'туда', 'сюда', 'здесь', 'потом', 'тогда', 'затем', 'при', 'про',
        'через', 'ради', 'среди', 'вокруг', 'перед', 'возле', 'около', 'вроде',
        'вопреки', 'следовательно', 'итак', 'однако', 'зато', 'причём', 'причем',
        'ведь', 'пожалуйста', 'очень', 'много', 'несколько', 'какой', 'который',
        'такой', 'этот', 'сам', 'свой', 'наш', 'ваш', 'их', 'его', 'ее', 'мой',
        'твой', 'каждый', 'любой', 'другой', 'иной', 'весь', 'всё', 'один', 'два',
        'три', 'четыре', 'пять', 'шесть', 'семь', 'восемь', 'девять', 'десять',
    }

    all_words = []
    for text in texts:
        if not text:
            continue
        words = re.findall(r'\b[а-яёa-z]+\b', text.lower())
        for word in words:
            if len(word) >= min_length and word not in stop_words:
                all_words.append(word)

    word_counts = Counter(all_words)

    return [
        {'word': word, 'count': count}
        for word, count in word_counts.most_common(top_n)
    ]


def interpret_sentiment_score(score: float) -> str:
    if score >= 0.5:
        return "Преобладает позитивная тональность"
    elif score >= 0.2:
        return "В целом позитивная тональность"
    elif score >= -0.2:
        return "Нейтральная тональность"
    elif score >= -0.5:
        return "В целом негативная тональность"
    else:
        return "Преобладает негативная тональность"


def get_question_variants_texts(question: Questions) -> List[str]:
    settings = question.get_all_settings()
    variants = []

    if 'variant_point' in settings:
        try:
            data = json.loads(settings['variant_point'])
            if isinstance(data, list):
                for item in data:
                    if isinstance(item, dict) and 'text' in item:
                        variants.append(item['text'])
        except:
            pass

    return variants


def get_question_points_map(question: Questions) -> Dict[str, int]:
    settings = question.get_all_settings()
    points_map = {}

    if 'variant_point' in settings:
        try:
            variants = json.loads(settings['variant_point'])
            if isinstance(variants, list):
                for v in variants:
                    if isinstance(v, dict):
                        text = v.get('text', '')
                        points = v.get('points', 0)
                        if text:
                            points_map[text] = points
        except:
            pass

    return points_map


def calculate_basic_metrics(form: Forms, date_from: str = None, date_to: str = None, user_id: int = None) -> Dict[str, Any]:
    from django.contrib.auth import get_user_model
    User = get_user_model()

    attempts_qs = Attempts.objects.filter(form=form)
    if date_from:
        attempts_qs = attempts_qs.filter(date_created__gte=date_from)
    if date_to:
        attempts_qs = attempts_qs.filter(date_created__lte=date_to)
    if user_id:
        attempts_qs = attempts_qs.filter(user_id=user_id)

    registered_users = set()
    anonymous_attempts_list = []

    for attempt in attempts_qs:
        if attempt.user:
            registered_users.add(attempt.user_id)
        else:
            anonymous_attempts_list.append(attempt)

    total_respondents = len(registered_users) + len(anonymous_attempts_list)

    completed_registered_users = set()
    completed_anonymous_attempts = 0

    for user_id_val in registered_users:
        user_attempts = attempts_qs.filter(user_id=user_id_val)
        if user_attempts.filter(is_complete=True).exists():
            completed_registered_users.add(user_id_val)

    for attempt in anonymous_attempts_list:
        if attempt.is_complete:
            completed_anonymous_attempts += 1

    completed_respondents = len(
        completed_registered_users) + completed_anonymous_attempts
    completion_rate = round((completed_respondents / total_respondents)
                            * 100, 1) if total_respondents > 0 else 0.0

    completion_times = []
    for attempt in attempts_qs.filter(is_complete=True):
        answers = Answers.objects.filter(
            attempt=attempt).order_by('date_create')
        if answers.count() >= 1:
            first_ans = answers.first()
            last_ans = answers.last()
            if first_ans.date_create and last_ans.date_create:
                delta = (last_ans.date_create -
                         first_ans.date_create).total_seconds()
                if 0 < delta < 3600 * 24:
                    completion_times.append(delta)

    avg_completion_time = round(statistics.mean(
        completion_times), 1) if completion_times else None

    all_answers = Answers.objects.filter(
        attempt__in=attempts_qs).order_by('date_create')
    first_answer_date = all_answers.first().date_create if all_answers.exists() else None
    last_answer_date = all_answers.last().date_create if all_answers.exists() else None

    return {
        'total_respondents': total_respondents,
        'completed_respondents': completed_respondents,
        'completion_rate': completion_rate,
        'avg_completion_time': avg_completion_time,
        'avg_time_formatted': format_time(avg_completion_time) if avg_completion_time else None,
        'first_answer_date': first_answer_date,
        'last_answer_date': last_answer_date,
    }


def get_form_respondents(form: Forms) -> List[Dict]:
    from django.contrib.auth import get_user_model
    User = get_user_model()

    respondents = []
    attempts = Attempts.objects.filter(
        form=form, is_complete=True).order_by('date_created')

    users_data = {}
    anonymous_attempts = []

    for attempt in attempts:
        if attempt.user:
            user_id = attempt.user.user_id
            if user_id not in users_data:
                users_data[user_id] = {
                    'user': attempt.user,
                    'attempts': [],
                    'first_attempt_date': attempt.date_created,
                    'last_attempt_date': attempt.date_created,
                }
            else:
                if attempt.date_created < users_data[user_id]['first_attempt_date']:
                    users_data[user_id]['first_attempt_date'] = attempt.date_created
                if attempt.date_created > users_data[user_id]['last_attempt_date']:
                    users_data[user_id]['last_attempt_date'] = attempt.date_created

            users_data[user_id]['attempts'].append(attempt)
        else:
            anonymous_attempts.append(attempt)

    for user_id, data in users_data.items():
        user = data['user']
        respondent_attempts = []

        sorted_user_attempts = sorted(
            data['attempts'], key=lambda a: a.date_created)
        for idx, attempt in enumerate(sorted_user_attempts, start=1):
            answers_data = []
            total_score = 0
            max_score = 0

            for answer in Answers.objects.filter(attempt=attempt).select_related('question').order_by('question__order'):
                answer_score = extract_answer_score(answer)
                answer_value = extract_answer_value(answer)

                if isinstance(answer_value, list):
                    answer_text_display = ", ".join(
                        str(x) for x in answer_value)
                else:
                    answer_text_display = answer_value or '(нет ответа)'

                max_points = get_question_max_score(answer.question)

                total_score += answer_score
                max_score += max_points

                answers_data.append({
                    'question_id': answer.question.id,
                    'question_text': answer.question.get_text(),
                    'question_type': answer.question.type.name_slug if answer.question.type else 'text',
                    'answer': answer_text_display,
                    'points': answer_score,
                    'max_points': max_points,
                })

            respondent_attempts.append({
                'attempt_id': attempt.id,
                'attempt_number': idx,
                'date_created': attempt.date_created.isoformat(),
                'answers': answers_data,
                'total_score': total_score,
                'max_score': max_score,
                'percentage': round((total_score / max_score) * 100, 1) if max_score > 0 else 0,
            })

        respondents.append({
            'id': user.user_id,
            'username': user.username,
            'email': user.email,
            'is_anonymous': False,
            'attempts': respondent_attempts,
            'total_attempts': len(respondent_attempts),
            'first_activity': data['first_attempt_date'].isoformat(),
            'last_activity': data['last_attempt_date'].isoformat(),
        })

    for idx, attempt in enumerate(anonymous_attempts, start=1):
        answers_data = []
        total_score = 0
        max_score = 0

        for answer in Answers.objects.filter(attempt=attempt).select_related('question').order_by('question__order'):
            answer_score = extract_answer_score(answer)
            answer_value = extract_answer_value(answer)

            if isinstance(answer_value, list):
                answer_text_display = ", ".join(str(x) for x in answer_value)
            else:
                answer_text_display = answer_value or '(нет ответа)'

            max_points = get_question_max_score(answer.question)

            total_score += answer_score
            max_score += max_points

            answers_data.append({
                'question_id': answer.question.id,
                'question_text': answer.question.get_text(),
                'question_type': answer.question.type.name_slug if answer.question.type else 'text',
                'answer': answer_text_display,
                'points': answer_score,
                'max_points': max_points,
            })

        respondents.append({
            'id': f"anon_{attempt.id}",
            'display_id': idx,
            'username': f'Аноним №{idx}',
            'email': None,
            'is_anonymous': True,
            'attempts': [{
                'attempt_id': attempt.id,
                'attempt_number': 1,
                'date_created': attempt.date_created.isoformat(),
                'answers': answers_data,
                'total_score': total_score,
                'max_score': max_score,
                'percentage': round((total_score / max_score) * 100, 1) if max_score > 0 else 0,
            }],
            'total_attempts': 1,
            'first_activity': attempt.date_created.isoformat(),
            'last_activity': attempt.date_created.isoformat(),
        })

    respondents.sort(key=lambda x: x.get('last_activity', ''), reverse=True)
    return respondents


def get_respondent_descriptive_data(form: Forms, respondent_id: str) -> Dict[str, Any]:
    from django.contrib.auth import get_user_model
    User = get_user_model()

    questions = Questions.objects.filter(form=form).order_by('order')

    if respondent_id.startswith('anon_'):
        attempt_id = int(respondent_id.split('_')[1])
        try:
            attempt = Attempts.objects.get(
                id=attempt_id, form=form, is_complete=True)
        except Attempts.DoesNotExist:
            return None
        username = f'Аноним (попытка #{attempt_id})'
        is_anonymous = True
        attempts_list = [attempt]
    else:
        try:
            user = User.objects.get(user_id=respondent_id)
        except User.DoesNotExist:
            return None
        username = user.username
        is_anonymous = False
        attempts_list = list(Attempts.objects.filter(
            form=form, user=user, is_complete=True).order_by('date_created'))

    if not attempts_list:
        return None

    questions_data = []

    for idx, question in enumerate(questions, start=1):
        question_result = analyze_question(question, form, user_id=None)

        per_attempt_answers = []
        per_attempt_points = {}

        for attempt_num, attempt in enumerate(attempts_list, start=1):
            answer = Answers.objects.filter(
                question=question, attempt=attempt).first()

            answer_value = None
            answer_date = None
            earned_points = 0
            max_points = 0

            if answer:
                answer_value = extract_answer_value(answer)
                answer_date = answer.date_create
                earned_points = extract_answer_score(answer)
                max_points = get_question_max_score(question)

            per_attempt_answers.append({
                'attempt_id': attempt.id,
                'attempt_number': attempt_num,
                'value': answer_value,
                'date': answer_date.isoformat() if answer_date else None
            })

            per_attempt_points[attempt.id] = {
                'earned': earned_points,
                'max': max_points
            }

        question_result['per_attempt_answers'] = per_attempt_answers
        question_result['per_attempt_points'] = per_attempt_points

        if 'order' not in question_result:
            question_result['order'] = idx

        questions_data.append(question_result)

    return {
        'username': username,
        'is_anonymous': is_anonymous,
        'total_attempts': len(attempts_list),
        'questions': questions_data,
        'total_questions': len(questions_data),
    }


def get_respondent_attempt_data(form: Forms, attempt_id: int) -> Dict[str, Any]:
    try:
        attempt = Attempts.objects.get(
            id=attempt_id, form=form, is_complete=True)
    except Attempts.DoesNotExist:
        return None

    username = attempt.user.username if attempt.user else f'Аноним (попытка #{attempt.id})'

    answers_data = []
    total_score = 0
    max_score = 0

    for answer in Answers.objects.filter(attempt=attempt).select_related('question').order_by('question__order'):
        question = answer.question
        question_type = question.type.name_slug if question.type else 'text'
        settings = question.get_all_settings()

        answer_score = extract_answer_score(answer)
        answer_value = extract_answer_value(answer)

        if question_type == 'matrix':
            answer_display = format_matrix_answer(answer, question, settings)
        elif question_type == 'ranking':
            answer_display = format_ranking_answer(answer, question, settings)
        elif isinstance(answer_value, list):
            answer_display = ", ".join(str(x) for x in answer_value)
        else:
            answer_display = answer_value or "(нет ответа)"

        max_points = get_question_max_score(question)

        total_score += answer_score
        max_score += max_points

        answers_data.append({
            'question_id': question.id,
            'question_order': question.order,
            'question_text': question.get_text(),
            'question_type': question_type,
            'question_type_display': question.type.name if question.type else 'Текстовое поле',
            'answer_raw': answer_display,
            'answer_value': answer_value,
            'points': answer_score,
            'max_points': max_points,
            'settings': settings,
            'date_created': answer.date_create.isoformat() if answer.date_create else None,
        })

    return {
        'attempt_id': attempt.id,
        'username': username,
        'date_created': attempt.date_created.isoformat(),
        'answers': answers_data,
        'total_score': total_score,
        'max_score': max_score,
        'percentage': round((total_score / max_score) * 100, 1) if max_score > 0 else 0,
        'is_anonymous': attempt.user is None,
    }


def format_matrix_answer(answer, question: Questions, settings: Dict) -> str:
    import json

    raw_data = extract_raw_data(answer)

    if not raw_data:
        return "<div class='text-muted'>(нет ответов)</div>"

    columns = []
    rows = []

    if 'column' in settings:
        try:
            columns_json = settings['column']
            if isinstance(columns_json, str):
                columns = json.loads(columns_json)
            else:
                columns = columns_json
        except:
            columns = []

    if 'row' in settings:
        try:
            rows_json = settings['row']
            if isinstance(rows_json, str):
                rows = json.loads(rows_json)
            else:
                rows = rows_json
        except:
            rows = []

    rows_texts = []
    for r in rows:
        if isinstance(r, dict):
            rows_texts.append(r.get('text', str(r)))
        else:
            rows_texts.append(str(r))

    cols_texts = []
    for c in columns:
        if isinstance(c, dict):
            cols_texts.append(c.get('text', str(c)))
        else:
            cols_texts.append(str(c))

    view_type = settings.get('view_type', '1')
    is_choice_matrix = view_type in ['1', '2']
    is_text_matrix = view_type == '3'

    if not rows_texts or not cols_texts:
        return "<div class='text-muted'>(не удалось определить структуру матрицы)</div>"

    matrix_data = {}
    for item in raw_data:
        if isinstance(item, dict):
            order = item.get('order', 0)
            answer_text = item.get('answer', '')
            if answer_text is not None:
                matrix_data[order] = str(
                    answer_text).strip() if answer_text != '' else ''

    html = '<div class="matrix-answer-table" style="overflow-x: auto;">'
    html += '<table class="table table-sm table-bordered" style="font-size: 0.9rem; margin-bottom: 0;">'

    html += '<thead class="table-light">'
    html += '<tr><th style="min-width: 120px;">Строка / Колонка</th>'
    for col in cols_texts:
        html += f'<th class="text-center" style="min-width: 80px;">{escape_html(col)}</th>'
    html += '</tr></thead><tbody>'

    for row_idx, row_text in enumerate(rows_texts):
        html += '<tr>'
        html += f'<th class="small" style="background-color: #f8f9fa;">{escape_html(row_text)}</th>'

        for col_idx, col_text in enumerate(cols_texts):
            order = row_idx * len(cols_texts) + col_idx + 1
            answer_value = matrix_data.get(order, '')

            if answer_value and answer_value != '':
                if is_choice_matrix:
                    html += f'''
                    <td class="text-center align-middle bg-success bg-opacity-25" style="vertical-align: middle;">
                        <i class="bi bi-check-lg text-success" style="font-size: 1.2rem;"></i>
                    </td>
                    '''
                else:
                    display_value = answer_value[:50] + \
                        '...' if len(answer_value) > 50 else answer_value
                    html += f'''
                    <td class="align-middle" style="background-color: #e8f4fd;">
                        <div class="small">{escape_html(display_value)}</div>
                    </td>
                    '''
            else:
                html += '<td class="text-center text-muted align-middle">—</td>'

        html += '</tr>'

    html += '</tbody></table></div>'

    return html


def format_ranking_answer(answer, question: Questions, settings: Dict) -> str:
    raw_data = extract_raw_data(answer)

    if not raw_data:
        return "<div class='text-muted'>(нет ответов)</div>"

    sorted_items = sorted(raw_data, key=lambda x: x.get('order', 0))

    valid_items = [item for item in sorted_items if item.get(
        'answer') and item.get('answer').strip()]

    if not valid_items:
        return "<div class='text-muted'>(нет ответов)</div>"

    max_score = get_question_max_score(question)

    html = '<div class="ranking-answer" style="max-height: 400px; overflow-y: auto;">'
    html += '<ol class="list-group list-group-numbered mb-0" style="margin-bottom: 0;">'

    for idx, item in enumerate(valid_items):
        answer_text = item.get('answer', '')
        score = item.get('score', 0)

        if score > 0:
            badge_class = 'bg-primary'
            score_text = f'{score} / {max_score} баллов'
        else:
            badge_class = 'bg-secondary'
            score_text = f'0 / {max_score} баллов'

        html += f'''
        <li class="list-group-item d-flex justify-content-between align-items-center">
            <span class="me-3"> {escape_html(answer_text)}</span>
            <span class="badge {badge_class} rounded-pill">{score_text}</span>
        </li>
        '''

    html += '</ol></div>'

    return html


def escape_html(text):
    if not text:
        return ''
    return (str(text)
            .replace('&', '&amp;')
            .replace('<', '&lt;')
            .replace('>', '&gt;')
            .replace('"', '&quot;')
            .replace("'", '&#39;')
            )


def calculate_descriptive_metrics(form: Forms, user_id: int = None) -> Dict[str, Any]:
    questions = Questions.objects.filter(form=form).order_by('order')
    questions_data = []

    for question in questions:
        question_data = analyze_question(question, form, user_id)
        questions_data.append(question_data)

    return {
        'questions': questions_data,
        'total_questions': len(questions_data),
    }


def analyze_question(question: Questions, form: Forms, user_id: int = None) -> Dict[str, Any]:
    question_type = question.type.name_slug if question.type else 'text'
    settings = question.get_all_settings()
    question_text = settings.get('text', '')

    attempts = Attempts.objects.filter(form=form, is_complete=True)
    if user_id:
        attempts = attempts.filter(user_id=user_id)

    answers = Answers.objects.filter(question=question, attempt__in=attempts)

    result = {
        'id': question.id,
        'order': question.order,
        'text': question_text,
        'type': question_type,
        'type_display': question.type.name if question.type else 'Текстовое поле',
        'total_answers': answers.count(),
        'has_answers': answers.count() > 0,
    }

    if answers.count() == 0:
        result['analysis'] = {
            'no_data': True,
            'message': 'Нет ответов на этот вопрос'
        }
        return result

    if question_type == 'static':
        result['analysis'] = None
    elif question_type == 'text':
        result['analysis'] = analyze_text_question(answers)
    elif question_type == 'choice':
        result['analysis'] = analyze_choice_question(
            question, answers, settings)
    elif question_type == 'numeric':
        result['analysis'] = analyze_numeric_question(answers, settings)
    elif question_type == 'datetime':
        result['analysis'] = analyze_datetime_question(answers, settings)
    elif question_type == 'file':
        result['analysis'] = analyze_file_question(answers)
    elif question_type == 'matrix':
        result['analysis'] = analyze_matrix_question(answers, settings)
    elif question_type == 'ranking':
        result['analysis'] = analyze_ranking_question(
            question, answers, settings)

    return result


def analyze_text_question(answers) -> Dict[str, Any]:
    texts = []
    for a in answers:
        val = extract_answer_value(a)
        if val:
            texts.append(str(val))

    if not texts:
        return {'type': 'text', 'total': 0, 'avg_length': 0}

    lengths = [len(t) for t in texts]

    return {
        'type': 'text',
        'total': len(texts),
        'avg_length': round(statistics.mean(lengths), 1) if lengths else 0,
        'min_length': min(lengths) if lengths else 0,
        'max_length': max(lengths) if lengths else 0,
        'texts': texts[:10],
    }


def analyze_choice_question(question: Questions, answers, settings: Dict) -> Dict[str, Any]:
    variants_raw = []
    if 'variant_point' in settings:
        try:
            variants_raw = json.loads(settings['variant_point'])
        except:
            variants_raw = []

    answer_counts = Counter()
    total_answers_count = 0

    for answer in answers:
        val = extract_answer_value(answer)
        if val:
            vals = val if isinstance(val, list) else [val]
            for v in vals:
                if v:
                    answer_counts[str(v)] += 1
                    total_answers_count += 1

    total_respondents = answers.count()

    distribution = []

    for variant in variants_raw:
        if isinstance(variant, dict):
            text = variant.get('text', '')
            if text:
                count = answer_counts.get(text, 0)
                percentage_of_selections = round(
                    (count / total_answers_count) * 100, 1) if total_answers_count > 0 else 0
                distribution.append({
                    'text': text,
                    'count': count,
                    'percentage': percentage_of_selections,
                })

    for answer_text, count in answer_counts.items():
        exists = any(d['text'] == answer_text for d in distribution)
        if not exists and answer_text:
            percentage = round((count / total_answers_count)
                               * 100, 1) if total_answers_count > 0 else 0
            distribution.append({
                'text': answer_text,
                'count': count,
                'percentage': percentage,
                'unexpected': True,
            })

    distribution.sort(key=lambda x: x['count'], reverse=True)

    view_type = settings.get('view_type', '1')
    choice_type = 'single' if view_type == '1' else 'multiple'

    return {
        'type': 'choice',
        'choice_type': choice_type,
        'total_answers': total_respondents,
        'total_selections': total_answers_count,
        'distribution': distribution,
        'chart_type': 'pie',
    }


def analyze_numeric_question(answers, settings: Dict) -> Dict[str, Any]:
    values = []

    for answer in answers:
        val = extract_answer_value(answer)
        if val is not None:
            try:
                if isinstance(val, list):
                    for v in val:
                        if v is None or (isinstance(v, str) and not v.strip()):
                            continue
                        values.append(float(v))
                elif isinstance(val, (int, float)):
                    values.append(float(val))
                elif isinstance(val, str) and val.strip():
                    values.append(float(val))
            except (ValueError, TypeError):
                continue

    if not values:
        return {
            'type': 'numeric',
            'total': 0,
            'values': [],
            'histogram': [],
            'min': None,
            'max': None,
            'avg': None,
            'median': None,
            'std': None,
            'modes': [], 
            'mode_count': 0,
        }

    values.sort()

    total = len(values)
    min_val = min(values)
    max_val = max(values)
    avg_val = sum(values) / total
    median_val = values[total // 2] if total % 2 == 1 else (
        values[total//2 - 1] + values[total//2]) / 2

    from collections import Counter
    counter = Counter(values)
    max_freq = counter.most_common(1)[0][1] if counter else 0
    
    modes = []
    if max_freq > 1:
        for val, freq in counter.items():
            if freq == max_freq:
                modes.append(round(val, 2))
    else:
        modes = []
        max_freq = 0

    result = {
        'type': 'numeric',
        'total': total,
        'min': round(min_val, 2),
        'max': round(max_val, 2),
        'avg': round(avg_val, 2),
        'median': round(median_val, 2),
        'modes': modes,
        'mode_count': max_freq,
        'mode_text': format_modes_text(modes, max_freq),
        'values': values,
    }

    if len(values) > 1:
        variance = sum((x - avg_val) ** 2 for x in values) / len(values)
        result['std'] = round(variance ** 0.5, 2)

    unique_count = len(set(values))
    bins_count = min(10, unique_count, total)
    if bins_count < 2 and unique_count > 1:
        bins_count = 2

    result['histogram'] = create_histogram(
        values, min_val, max_val, bins_count)

    return result


def format_modes_text(modes: List[float], count: int) -> str:
    if not modes:
        return "Нет моды"
    
    if len(modes) == 1:
        return f"{modes[0]} (×{count})"
    else:
        modes_str = ", ".join(str(m) for m in modes)
        return f"{modes_str} (×{count})"


def analyze_datetime_question(answers, settings: Dict) -> Dict[str, Any]:
    from collections import Counter

    view_type = settings.get('view_type', '1')

    view_type_name = {
        '1': 'Дата',
        '2': 'Время',
        '3': 'Дата и время'
    }.get(str(view_type), 'Дата')

    dates = []
    times = []
    datetimes = []

    for answer in answers:
        val = extract_answer_value(answer)
        if val:
            try:
                if isinstance(val, list):
                    val = val[0] if val else None
                if not val:
                    continue

                dt_str = str(val)
                dt = None

                for fmt in ['%Y-%m-%d', '%H:%M', '%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S']:
                    try:
                        dt = datetime.strptime(dt_str, fmt)
                        break
                    except ValueError:
                        continue

                if dt is None:
                    dt = datetime.fromisoformat(dt_str.replace('Z', '+00:00'))

                if view_type == '1':
                    dates.append(dt.date())
                elif view_type == '2':
                    times.append(dt.time())
                else:
                    datetimes.append(dt)

            except (ValueError, TypeError):
                continue

    result = {
        'type': 'datetime',
        'view_type': view_type,
        'view_type_name': view_type_name,
        'total': len(dates) if view_type == '1' else (len(times) if view_type == '2' else len(datetimes)),
    }

    if view_type == '1' and dates:
        min_val = min(dates)
        max_val = max(dates)
        result['min'] = min_val.strftime('%d.%m.%Y')
        result['max'] = max_val.strftime('%d.%m.%Y')

        date_counts = Counter(d.strftime('%d.%m.%Y') for d in dates)
        result['distribution'] = [
            {'date': k, 'count': v}
            for k, v in sorted(date_counts.items())
        ]

    elif view_type == '2' and times:
        min_val = min(times)
        max_val = max(times)
        result['min'] = min_val.strftime('%H:%M')
        result['max'] = max_val.strftime('%H:%M')

        hour_counts = Counter(t.hour for t in times)
        result['distribution'] = [
            {'date': f'{hour}:00', 'count': count}
            for hour, count in sorted(hour_counts.items())
        ]

    elif view_type == '3' and datetimes:
        min_val = min(datetimes)
        max_val = max(datetimes)
        result['min'] = min_val.strftime('%d.%m.%Y %H:%M')
        result['max'] = max_val.strftime('%d.%m.%Y %H:%M')

        date_counts = Counter(d.strftime('%d.%м.%Y') for d in datetimes)
        result['distribution'] = [
            {'date': k, 'count': v}
            for k, v in sorted(date_counts.items())
        ]

    return result


def analyze_file_question(answers) -> Dict[str, Any]:
    total = answers.count()
    with_files = 0

    for answer in answers:
        val = extract_answer_value(answer)
        if val:
            with_files += 1

    return {
        'type': 'file',
        'total': total,
        'with_files': with_files,
        'upload_rate': round((with_files / total) * 100, 1) if total > 0 else 0,
    }


def analyze_matrix_question(answers, settings: Dict) -> Dict[str, Any]:
    columns = []
    rows = []

    if 'column' in settings:
        try:
            columns_json = settings['column']
            if isinstance(columns_json, str):
                columns = json.loads(columns_json)
            else:
                columns = columns_json
        except:
            columns = []

    if 'row' in settings:
        try:
            rows_json = settings['row']
            if isinstance(rows_json, str):
                rows = json.loads(rows_json)
            else:
                rows = rows_json
        except:
            rows = []

    if not rows and not columns:
        return {
            'type': 'matrix',
            'columns': [],
            'rows': [],
            'total_answers': answers.count(),
            'total_responses': 0,
            'matrix_counts': {},
            'matrix_for_display': []
        }

    rows_texts = []
    for r in rows:
        if isinstance(r, dict):
            rows_texts.append(r.get('text', str(r)))
        else:
            rows_texts.append(str(r))

    cols_texts = []
    for c in columns:
        if isinstance(c, dict):
            cols_texts.append(c.get('text', str(c)))
        else:
            cols_texts.append(str(c))

    matrix_counts = {}
    for row_text in rows_texts:
        matrix_counts[row_text] = {}
        for col_text in cols_texts:
            matrix_counts[row_text][col_text] = 0

    total_responses = 0

    for answer in answers:
        raw_data = extract_raw_data(answer)

        if raw_data:
            total_responses += 1

            for item in raw_data:
                if not isinstance(item, dict):
                    continue

                order = item.get('order', 0)
                answer_text = item.get('answer', '')

                if not answer_text or (isinstance(answer_text, str) and not answer_text.strip()):
                    continue

                idx = order - 1
                if idx < 0:
                    continue

                total_cells = len(rows_texts) * len(cols_texts)
                if idx >= total_cells:
                    continue

                row_idx = idx // len(cols_texts)
                col_idx = idx % len(cols_texts)

                if row_idx < len(rows_texts) and col_idx < len(cols_texts):
                    row_text = rows_texts[row_idx]
                    col_text = cols_texts[col_idx]

                    answer_str = str(answer_text).strip()

                    if answer_str.lower() == col_text.lower():
                        matrix_counts[row_text][col_text] += 1
                    elif answer_str in ['1', 'true', 'True', 'yes', 'Yes', 'да', 'Да']:
                        matrix_counts[row_text][col_text] += 1
                    elif answer_str and answer_str != '':
                        if any(answer_str.lower() == c.lower() for c in cols_texts):
                            for c in cols_texts:
                                if answer_str.lower() == c.lower():
                                    matrix_counts[row_text][c] += 1
                                    break
                        else:
                            pass

    matrix_for_display = []
    for row_text in rows_texts:
        row_data = {'row': row_text, 'columns': []}
        for col_text in cols_texts:
            count = matrix_counts[row_text][col_text]
            percentage = round((count / total_responses) *
                               100, 1) if total_responses > 0 else 0
            row_data['columns'].append({
                'col': col_text,
                'count': count,
                'percentage': percentage
            })
        matrix_for_display.append(row_data)

    return {
        'type': 'matrix',
        'columns': cols_texts,
        'rows': rows_texts,
        'total_answers': answers.count(),
        'total_responses': total_responses,
        'matrix_counts': matrix_counts,
        'matrix_for_display': matrix_for_display,
    }


def analyze_ranking_question(question: Questions, answers, settings: Dict) -> Dict[str, Any]:
    variants_raw = []
    if 'variant_point' in settings:
        try:
            variants_raw = json.loads(settings['variant_point'])
        except:
            variants_raw = []

    variant_positions = {}

    for answer in answers:
        raw_data = extract_raw_data(answer)

        for item in raw_data:
            if isinstance(item, dict):
                answer_text = item.get('answer')
                position = item.get('order')

                if answer_text and position is not None:
                    if answer_text not in variant_positions:
                        variant_positions[answer_text] = []
                    variant_positions[answer_text].append(position)

    variants_stats = []
    avg_positions = {}

    for text, positions in variant_positions.items():
        if positions:
            avg_pos = round(statistics.mean(positions), 2)
            avg_positions[text] = avg_pos

            variants_stats.append({
                'text': text,
                'avg_position': avg_pos,
                'min_position': min(positions),
                'max_position': max(positions),
                'count': len(positions),
            })

    variants_stats.sort(key=lambda x: x['avg_position'])

    all_variants = []
    for v in variants_raw:
        if isinstance(v, dict):
            text = v.get('text', '')
            if text and text not in all_variants:
                all_variants.append(text)

    for variant in all_variants:
        if variant not in [v['text'] for v in variants_stats]:
            variants_stats.append({
                'text': variant,
                'avg_position': None,
                'min_position': None,
                'max_position': None,
                'count': 0,
            })

    return {
        'type': 'ranking',
        'total_answers': answers.count(),
        'variants': all_variants,
        'avg_positions': avg_positions,
        'ranking': [item['text'] for item in variants_stats if item['avg_position'] is not None],
        'variants_stats': variants_stats,
    }


def calculate_diagnostic_metrics(form: Forms) -> Dict[str, Any]:
    questions = list(Questions.objects.filter(form=form).order_by('order'))

    numeric_questions = []
    for q in questions:
        if q.type and q.type.name_slug == 'numeric':
            numeric_questions.append(q)

    result = {
        'correlations': [],
        'cross_tabs': [],
        'time_analysis': None,
        'test_results': None,
        'available_questions_for_correlation': [],
    }

    for q in numeric_questions:
        result['available_questions_for_correlation'].append({
            'id': q.id,
            'text': q.get_text(),
            'order': q.order,
        })

    if len(numeric_questions) >= 2:
        result['correlations'] = calculate_correlations(
            form, numeric_questions)

    choice_questions = [
        q for q in questions if q.type and q.type.name_slug == 'choice']
    if len(choice_questions) >= 2:
        result['cross_tabs'] = calculate_cross_tabs(form, choice_questions[:2])

    result['time_analysis'] = analyze_answer_times(form)
    result['test_results'] = analyze_test_results(form, questions)

    return result


def calculate_correlations(form: Forms, questions: List[Questions]) -> List[Dict]:
    if len(questions) < 2:
        return []

    attempt_data = {}

    for question in questions:
        answers = Answers.objects.filter(
            question=question,
            attempt__form=form,
            attempt__is_complete=True
        ).select_related('attempt')

        for answer in answers:
            attempt_id = answer.attempt_id
            if attempt_id not in attempt_data:
                attempt_data[attempt_id] = {}

            val = extract_flat_answer(answer)
            if val is not None:
                try:
                    numeric_val = float(val)
                    attempt_data[attempt_id][question.id] = numeric_val
                except (ValueError, TypeError):
                    pass

    correlations = []

    for q1, q2 in combinations(questions, 2):
        pairs = []
        for attempt_id, values in attempt_data.items():
            if q1.id in values and q2.id in values:
                pairs.append((values[q1.id], values[q2.id]))

        if len(pairs) >= 3:
            x_vals = [p[0] for p in pairs]
            y_vals = [p[1] for p in pairs]
            correlation = pearson_correlation(x_vals, y_vals)

            if correlation is not None:
                correlations.append({
                    'question_1': {
                        'id': q1.id,
                        'text': q1.get_text(),
                        'order': q1.order,
                    },
                    'question_2': {
                        'id': q2.id,
                        'text': q2.get_text(),
                        'order': q2.order,
                    },
                    'coefficient': round(correlation, 3),
                    'strength': interpret_correlation(correlation),
                    'sample_size': len(pairs),
                })

    correlations.sort(key=lambda x: x['coefficient'], reverse=True)
    return correlations


def calculate_cross_tabs(form: Forms, questions: List[Questions]) -> List[Dict]:
    if len(questions) < 2:
        return []

    q1, q2 = questions[0], questions[1]

    q1_variants = get_question_variants_texts(q1)
    q2_variants = get_question_variants_texts(q2)

    cross_tab = {}
    for v1 in q1_variants:
        cross_tab[v1] = {v2: 0 for v2 in q2_variants}
    cross_tab['Другое'] = {v2: 0 for v2 in q2_variants}

    attempts = Attempts.objects.filter(
        form=form, is_complete=True).prefetch_related('answers_set')

    for attempt in attempts:
        answers = {a.question_id: a for a in attempt.answers_set.all()}

        if q1.id in answers and q2.id in answers:
            val1 = extract_answer_value(answers[q1.id])
            val2 = extract_answer_value(answers[q2.id])

            if isinstance(val1, list):
                val1 = val1[0] if val1 else None
            if isinstance(val2, list):
                val2 = val2[0] if val2 else None

            if val1 and val2:
                val1_str = str(val1)
                val2_str = str(val2)

                if val1_str in cross_tab:
                    if val2_str in cross_tab[val1_str]:
                        cross_tab[val1_str][val2_str] += 1
                else:
                    if val2_str in cross_tab['Другое']:
                        cross_tab['Другое'][val2_str] += 1

    return [{
        'question_1': {
            'id': q1.id,
            'text': q1.get_text(),
            'variants': q1_variants + ['Другое']
        },
        'question_2': {
            'id': q2.id,
            'text': q2.get_text(),
            'variants': q2_variants
        },
        'matrix': cross_tab,
    }]


def calculate_custom_cross_tab(form: Forms, questions: List[Questions]) -> Dict[str, Any]:
    if len(questions) < 2:
        return {'error': 'Выберите минимум 2 вопроса'}

    for q in questions:
        if not q.type or q.type.name_slug != 'choice':
            return {'error': f'Вопрос "{q.get_text()}" не является вопросом выбора'}

    attempts = Attempts.objects.filter(form=form, is_complete=True)

    if not attempts.exists():
        return {'error': 'Нет завершённых попыток для анализа'}

    answers_data = []

    for attempt in attempts:
        attempt_answers = {}
        has_all_answers = True

        for question in questions:
            answer = Answers.objects.filter(
                question=question, attempt=attempt).first()

            if answer:
                val = extract_answer_value(answer)
                if val:
                    if isinstance(val, list):
                        if len(val) == 1:
                            val_str = str(val[0]) if val[0] else '(пусто)'
                        else:
                            non_empty = [str(v) for v in val if v]
                            val_str = ', '.join(
                                non_empty) if non_empty else '(пусто)'
                    else:
                        val_str = str(val) if val else '(пусто)'

                    if val_str and val_str != '(пусто)':
                        attempt_answers[question.id] = val_str
                    else:
                        attempt_answers[question.id] = '(нет ответа)'
                else:
                    attempt_answers[question.id] = '(нет ответа)'
                    has_all_answers = False
            else:
                attempt_answers[question.id] = '(нет ответа)'
                has_all_answers = False

        answers_data.append(attempt_answers)

    if not answers_data:
        return {'error': 'Нет данных для анализа'}

    question_variants = {}
    for question in questions:
        variants_from_settings = get_question_variants_texts(question)

        if variants_from_settings:
            question_variants[question.id] = [
                v for v in variants_from_settings if v and v.strip()]
        else:
            unique_answers = set()
            for data in answers_data:
                ans = data.get(question.id)
                if ans and ans not in ['(нет ответа)', '(пусто)']:
                    if ', ' in ans:
                        for part in ans.split(', '):
                            if part and part not in ['(нет ответа)', '(пусто)']:
                                unique_answers.add(part.strip())
                    else:
                        unique_answers.add(ans)
            question_variants[question.id] = sorted(list(unique_answers))

    if len(questions) == 2:
        q1, q2 = questions[0], questions[1]
        q1_variants = question_variants[q1.id]
        q2_variants = question_variants[q2.id]

        if not q1_variants:
            q1_variants = ['Другое']
        if not q2_variants:
            q2_variants = ['Другое']

        matrix = {}
        for v1 in q1_variants:
            matrix[v1] = {v2: 0 for v2 in q2_variants}
        matrix['Другое'] = {v2: 0 for v2 in q2_variants}

        for data in answers_data:
            val1 = data.get(q1.id, '(нет ответа)')
            val2 = data.get(q2.id, '(нет ответа)')

            if val1 and ', ' in val1:
                val1 = val1.split(', ')[0]

            found_v1 = None
            for v in q1_variants:
                if v.lower() in val1.lower() or val1.lower() in v.lower():
                    found_v1 = v
                    break

            if not found_v1:
                if val1 in matrix:
                    found_v1 = val1
                else:
                    found_v1 = 'Другое'

            found_v2 = None
            for v in q2_variants:
                if v.lower() in val2.lower() or val2.lower() in v.lower():
                    found_v2 = v
                    break

            if not found_v2:
                if val2 in matrix[found_v1]:
                    found_v2 = val2
                else:
                    found_v2 = 'Другое'

            if found_v2 in matrix[found_v1]:
                matrix[found_v1][found_v2] += 1
            else:
                matrix[found_v1]['Другое'] = matrix[found_v1].get(
                    'Другое', 0) + 1

        row_totals = {}
        col_totals = {v2: 0 for v2 in q2_variants}
        col_totals['Другое'] = 0

        for v1 in q1_variants:
            row_totals[v1] = sum(matrix[v1].values())
            for v2 in q2_variants:
                col_totals[v2] += matrix[v1].get(v2, 0)
            col_totals['Другое'] += matrix[v1].get('Другое', 0)

        row_totals['Другое'] = sum(matrix['Другое'].values())
        for v2 in q2_variants:
            col_totals[v2] += matrix['Другое'].get(v2, 0)
        col_totals['Другое'] += matrix['Другое'].get('Другое', 0)

        grand_total = sum(row_totals.values())

        return {
            'type': '2d',
            'questions': [
                {'id': q1.id, 'text': q1.get_text(), 'variants': q1_variants},
                {'id': q2.id, 'text': q2.get_text(), 'variants': q2_variants}
            ],
            'matrix': matrix,
            'row_totals': row_totals,
            'col_totals': col_totals,
            'grand_total': grand_total,
            'total_respondents': len(answers_data)
        }

    else:
        combination_counts = {}

        for data in answers_data:
            combo_parts = []
            for q in questions:
                val = data.get(q.id, '(нет ответа)')
                if val and len(val) > 30:
                    val = val[:27] + '...'
                combo_parts.append(val)
            combo_key = ' | '.join(combo_parts)
            combination_counts[combo_key] = combination_counts.get(
                combo_key, 0) + 1

        sorted_combinations = sorted(
            combination_counts.items(), key=lambda x: x[1], reverse=True)[:15]

        combo_list = []
        for combo, count in sorted_combinations:
            combo_list.append({
                'label': combo,
                'count': count,
                'percentage': round((count / len(answers_data)) * 100, 1)
            })

        return {
            'type': 'multi',
            'questions': [
                {'id': q.id, 'text': q.get_text()}
                for q in questions
            ],
            'combinations': combo_list,
            'total_respondents': len(answers_data)
        }


def analyze_answer_times(form: Forms) -> Optional[Dict]:
    attempts = Attempts.objects.filter(form=form, is_complete=True)
    times = []

    for attempt in attempts:
        answers = Answers.objects.filter(
            attempt=attempt).order_by('date_create')

        if answers.count() >= 1:
            first = answers.first()
            last = answers.last()

            if first and last and first.date_create and last.date_create:
                duration = (last.date_create -
                            first.date_create).total_seconds()
                if 0 < duration < 3600 * 24:
                    times.append(duration)

    if not times:
        return None

    return {
        'avg_time': round(statistics.mean(times), 1),
        'min_time': round(min(times), 1),
        'max_time': round(max(times), 1),
        'median_time': round(statistics.median(times), 1),
    }


def analyze_test_results(form: Forms, questions: List[Questions]) -> Optional[Dict]:
    attempts = Attempts.objects.filter(form=form, is_complete=True)

    if not attempts.exists():
        return None

    scored_questions = []
    for question in questions:
        max_points = get_question_max_score(question)
        if max_points > 0:
            scored_questions.append({
                'question': question,
                'max_points': max_points
            })

    if not scored_questions:
        return None

    question_stats = {}
    for sq in scored_questions:
        q = sq['question']
        question_stats[q.id] = {
            'text': q.get_text(),
            'order': q.order,
            'max_points': sq['max_points'],
            'total_attempts': 0,
            'total_earned_points': 0,
            'correct_answers': 0,
            'wrong_answers': 0,
            'no_answers': 0,
        }

    attempt_scores = []

    for attempt in attempts:
        attempt_score = 0
        attempt_max = 0

        for sq in scored_questions:
            q = sq['question']
            max_points = sq['max_points']
            attempt_max += max_points

            answer = Answers.objects.filter(
                question=q, attempt=attempt).first()
            question_stats[q.id]['total_attempts'] += 1

            if answer:
                answer_score = extract_answer_score(answer)
                answer_value = extract_answer_value(answer)

                has_value = False
                if answer_value is not None:
                    if isinstance(answer_value, list):
                        has_value = len([v for v in answer_value if v]) > 0
                    elif isinstance(answer_value, str):
                        has_value = answer_value.strip() != ''
                    else:
                        has_value = True

                if has_value:
                    question_stats[q.id]['total_earned_points'] += answer_score
                    attempt_score += answer_score

                    if answer_score >= max_points:
                        question_stats[q.id]['correct_answers'] += 1
                    else:
                        question_stats[q.id]['wrong_answers'] += 1
                else:
                    question_stats[q.id]['no_answers'] += 1
            else:
                question_stats[q.id]['no_answers'] += 1

        if attempt_max > 0:
            attempt_scores.append({
                'score': attempt_score,
                'max': attempt_max,
                'percentage': (attempt_score / attempt_max) * 100
            })

    question_list = []
    total_correct_all = 0
    total_wrong_all = 0
    total_no_answer_all = 0
    total_attempts_all = 0

    for qid, stats in question_stats.items():
        total_attempts = stats['total_attempts']
        if total_attempts == 0:
            continue

        correct_count = stats['correct_answers']
        wrong_count = stats['wrong_answers']
        no_answer_count = stats['no_answers']

        correct_percentage = (correct_count / total_attempts) * \
            100 if total_attempts > 0 else 0

        avg_points = stats['total_earned_points'] / \
            total_attempts if total_attempts > 0 else 0
        points_percentage = (
            avg_points / stats['max_points']) * 100 if stats['max_points'] > 0 else 0

        question_list.append({
            'question_id': qid,
            'order': stats['order'],
            'text': stats['text'],
            'max_points': stats['max_points'],
            'avg_points': round(avg_points, 1),
            'points_percentage': round(points_percentage, 1),
            'correct_count': correct_count,
            'wrong_count': wrong_count,
            'no_answer_count': no_answer_count,
            'correct_percentage': round(correct_percentage, 1),
            'total_attempts': total_attempts
        })

        total_correct_all += correct_count
        total_wrong_all += wrong_count
        total_no_answer_all += no_answer_count
        total_attempts_all += total_attempts

    question_list.sort(key=lambda x: x['order'])

    if attempt_scores:
        avg_score = sum(a['score']
                        for a in attempt_scores) / len(attempt_scores)
        avg_percentage = sum(a['percentage']
                             for a in attempt_scores) / len(attempt_scores)
        max_total_points = attempt_scores[0]['max'] if attempt_scores else 0
    else:
        avg_score = 0
        avg_percentage = 0
        max_total_points = 0

    avg_correct_percentage = sum(q['correct_percentage']
                                 for q in question_list) / len(question_list) if question_list else 0

    return {
        'has_points': True,
        'avg_score': round(avg_score, 1),
        'max_score': max_total_points,
        'avg_percentage': round(avg_percentage, 1),
        'avg_correct_percentage': round(avg_correct_percentage, 1),
        'total_questions': len(question_list),
        'total_correct': total_correct_all,
        'total_wrong': total_wrong_all,
        'total_no_answer': total_no_answer_all,
        'total_attempts': total_attempts_all,
        'question_stats': question_list,
    }


def analyze_sentiment_fallback(text: str) -> Dict[str, Any]:
    positive_words = {
        'хорош', 'отличн', 'прекрасн', 'замечательн', 'люблю', 'нравит', 'удобн',
        'понятн', 'быстр', 'качествен', 'помощь', 'спасибо', 'благодар', 'доволен',
        'супер', 'класс', 'круто', 'великолепн', 'превосходн', 'идеальн', 'молодец',
        'умнич', 'восхитительн', 'рад', 'счастлив', 'горжусь', 'вдохновля',
        'интересн', 'полезн', 'эффективн', 'успешн', 'рекомендую', 'одобря',
    }

    negative_words = {
        'плох', 'ужасн', 'отвратительн', 'ненавиж', 'бесит', 'раздража',
        'непонятн', 'сложн', 'долго', 'медленн', 'ошибк', 'проблем', 'трудн',
        'неудобн', 'кошмар', 'грустн', 'печальн', 'разочарован', 'злюсь',
        'недоволен', 'жаль', 'обидн', 'скучн', 'бесполезн', 'неэффективн',
        'запутанн', 'глючн', 'сломал', 'не работает', 'не могу', 'не получается',
    }

    intensifiers = {
        'очень': 1.5, 'очень-очень': 2.0, 'крайне': 1.7, 'весьма': 1.3,
        'абсолютно': 1.5, 'совершенно': 1.4, 'довольно': 1.2, 'достаточно': 1.1,
        'слишком': 1.3, 'невероятно': 1.8, 'исключительно': 1.6,
    }

    negators = {'не', 'ни', 'нет', 'никак', 'нисколько'}

    if not text:
        return {
            'sentiment': 'neutral',
            'score': 0.0,
            'confidence': 0.0,
            'model_used': 'fallback',
        }

    text_lower = text.lower()
    words = re.findall(r'\b[а-яёa-z]+\b', text_lower)

    positive_count = 0
    negative_count = 0
    total_sentiment_words = 0

    for i, word in enumerate(words):
        is_negated = False
        if i > 0 and words[i-1] in negators:
            is_negated = True

        multiplier = 1.0
        if i > 0 and words[i-1] in intensifiers:
            multiplier = intensifiers[words[i-1]]

        found = False

        for pos_word in positive_words:
            if word.startswith(pos_word) or pos_word in word:
                if is_negated:
                    negative_count += 1 * multiplier
                else:
                    positive_count += 1 * multiplier
                total_sentiment_words += 1
                found = True
                break

        if not found:
            for neg_word in negative_words:
                if word.startswith(neg_word) or neg_word in word:
                    if is_negated:
                        positive_count += 1 * multiplier
                    else:
                        negative_count += 1 * multiplier
                    total_sentiment_words += 1
                    break

    if total_sentiment_words == 0:
        score = 0.0
        sentiment = 'neutral'
    else:
        score = (positive_count - negative_count) / \
            max(total_sentiment_words, 1)
        score = max(-1, min(1, score))

        if score >= 0.2:
            sentiment = 'positive'
        elif score <= -0.2:
            sentiment = 'negative'
        else:
            sentiment = 'neutral'

    return {
        'sentiment': sentiment,
        'score': round(score, 4),
        'confidence': abs(score),
        'model_used': 'fallback',
    }


def analyze_sentiment(text: str, use_ml: bool = None) -> Dict[str, Any]:
    try:
        from .sentiment_config import SENTIMENT_CONFIG
    except ImportError:
        SENTIMENT_CONFIG = {'USE_ML': False, 'FALLBACK_ON_ERROR': True}

    if use_ml is None:
        use_ml = SENTIMENT_CONFIG.get('USE_ML', False)

    if use_ml:
        try:
            from .ml_sentiment import analyze_sentiment_ml
            return analyze_sentiment_ml(text)
        except ImportError:
            pass
        except Exception:
            if SENTIMENT_CONFIG.get('FALLBACK_ON_ERROR', True):
                return analyze_sentiment_fallback(text)
            raise

    return analyze_sentiment_fallback(text)


def calculate_sentiment_metrics(form: Forms) -> Dict[str, Any]:
    text_questions = Questions.objects.filter(
        form=form, type__name_slug='text')

    if not text_questions:
        return {
            'total_texts': 0,
            'sentiment_distribution': {
                'positive': {'count': 0, 'percentage': 0},
                'neutral': {'count': 0, 'percentage': 0},
                'negative': {'count': 0, 'percentage': 0},
            },
            'keywords': [],
            'avg_sentiment': 0,
            'sentiment_label': 'Нет данных',
            'per_question': []
        }

    all_texts_with_meta = []

    for question in text_questions:
        answers = Answers.objects.filter(
            question=question,
            attempt__form=form,
            attempt__is_complete=True
        ).select_related('attempt')

        for answer in answers:
            val = extract_answer_value(answer)
            if val:
                all_texts_with_meta.append({
                    'question_id': question.id,
                    'text': str(val)
                })

    all_texts = [item['text'] for item in all_texts_with_meta]
    batch_results = [analyze_sentiment(text) for text in all_texts]

    per_question_stats = {}
    for meta, sentiment_result in zip(all_texts_with_meta, batch_results):
        qid = meta['question_id']
        if qid not in per_question_stats:
            per_question_stats[qid] = {
                'texts': [],
                'sentiments': []
            }
        per_question_stats[qid]['texts'].append(meta['text'])
        per_question_stats[qid]['sentiments'].append(sentiment_result)

    per_question = []
    for qid, data in per_question_stats.items():
        question = Questions.objects.get(id=qid)
        sentiment_counts = Counter(s['sentiment'] for s in data['sentiments'])
        total_q = len(data['sentiments'])
        avg_score = statistics.mean(s['score']
                                    for s in data['sentiments']) if total_q else 0

        per_question.append({
            'question_id': qid,
            'question_text': question.get_text(),
            'total_answers': total_q,
            'avg_sentiment': round(avg_score, 2),
            'sentiment_distribution': {
                'positive': {
                    'count': sentiment_counts.get('positive', 0),
                    'percentage': round((sentiment_counts.get('positive', 0) / total_q) * 100, 1) if total_q else 0,
                },
                'neutral': {
                    'count': sentiment_counts.get('neutral', 0),
                    'percentage': round((sentiment_counts.get('neutral', 0) / total_q) * 100, 1) if total_q else 0,
                },
                'negative': {
                    'count': sentiment_counts.get('negative', 0),
                    'percentage': round((sentiment_counts.get('negative', 0) / total_q) * 100, 1) if total_q else 0,
                },
            },
            'keywords': extract_keywords(data['texts'])[:10],
        })

    total = len(all_texts)
    all_sentiments = [r['sentiment'] for r in batch_results]
    all_scores = [r['score'] for r in batch_results]
    sentiment_counts = Counter(all_sentiments)
    avg_sentiment = statistics.mean(all_scores) if all_scores else 0

    return {
        'total_texts': total,
        'sentiment_distribution': {
            'positive': {
                'count': sentiment_counts.get('positive', 0),
                'percentage': round((sentiment_counts.get('positive', 0) / total) * 100, 1) if total else 0,
            },
            'neutral': {
                'count': sentiment_counts.get('neutral', 0),
                'percentage': round((sentiment_counts.get('neutral', 0) / total) * 100, 1) if total else 0,
            },
            'negative': {
                'count': sentiment_counts.get('negative', 0),
                'percentage': round((sentiment_counts.get('negative', 0) / total) * 100, 1) if total else 0,
            },
        },
        'keywords': extract_keywords(all_texts)[:20],
        'avg_sentiment': round(avg_sentiment, 2),
        'sentiment_label': interpret_sentiment_score(avg_sentiment),
        'per_question': per_question,
    }


def calculate_full_analytics(form: Forms) -> Dict[str, Any]:
    return {
        'form_id': form.id,
        'form_title': form.title,
        'basic_metrics': calculate_basic_metrics(form),
        'descriptive_metrics': calculate_descriptive_metrics(form),
        'diagnostic_metrics': calculate_diagnostic_metrics(form),
        'sentiment_metrics': calculate_sentiment_metrics(form),
    }


def get_correlation_question_choices(form: Forms) -> List[Dict]:
    questions = Questions.objects.filter(form=form)
    choices = []

    for q in questions:
        if q.type and q.type.name_slug == 'numeric':
            choices.append({
                'id': q.id,
                'text': q.get_text(),
                'order': q.order,
            })

    return choices
