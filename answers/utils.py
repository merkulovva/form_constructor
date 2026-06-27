import json
from django.utils import timezone
from django.db import transaction
from .models import Attempts, Answers


class SurveySessionManager:
    """Менеджер сессии опроса для автоматического сохранения ответов"""

    def __init__(self, request, form_obj):
        self.request = request
        self.form_obj = form_obj
        self.session_key = f'survey_attempt_{form_obj.id}'

    def get_or_create_attempt(self):
        """Получает или создает попытку прохождения опроса с проверкой лимита"""
        user = self.request.user if self.request.user.is_authenticated else None

        if not user:
            attempt_key = f'completed_attempts_{self.form_obj.id}'
            completed_attempts = self.request.session.get(attempt_key, 0)
            if self.form_obj.max_attempts > 0 and completed_attempts >= self.form_obj.max_attempts:
                raise PermissionError(
                    f'Вы исчерпали лимит попыток ({self.form_obj.max_attempts})')
        else:
            can_attempt, message = Attempts.can_user_attempt(
                self.form_obj, user)
            if not can_attempt:
                raise PermissionError(message)

        attempt_id = self.request.session.get(self.session_key)
        if attempt_id:
            try:
                attempt = Attempts.objects.get(
                    id=attempt_id, form=self.form_obj, is_complete=False)
                return attempt
            except Attempts.DoesNotExist:
                pass

        with transaction.atomic():
            attempt = Attempts.objects.create(
                form=self.form_obj,
                user=user if user else None,
                is_complete=False,
                date_created=timezone.now()
            )
            self.request.session[self.session_key] = attempt.id
            self.request.session.modified = True
            return attempt

    def complete_attempt(self):
        attempt_id = self.request.session.get(self.session_key)
        if attempt_id:
            try:
                attempt = Attempts.objects.get(id=attempt_id)
                attempt.is_complete = True
                attempt.save(update_fields=['is_complete'])
                if not attempt.user:
                    attempt_key = f'completed_attempts_{self.form_obj.id}'
                    self.request.session[attempt_key] = self.request.session.get(
                        attempt_key, 0) + 1
                    self.request.session.modified = True
                del self.request.session[self.session_key]
                self.request.session.modified = True
                return attempt
            except Attempts.DoesNotExist:
                pass
        return None

    def get_attempt(self):
        attempt_id = self.request.session.get(self.session_key)
        if attempt_id:
            try:
                return Attempts.objects.get(id=attempt_id)
            except Attempts.DoesNotExist:
                pass
        return None

    def save_answer(self, question, raw_value):
        """Сохраняет или обновляет ответ на вопрос, всегда обновляя date_create"""
        attempt = self.get_or_create_attempt()
        formatted_value = self.format_answer_value(question, raw_value)

        with transaction.atomic():
            answer, created = Answers.objects.update_or_create(
                attempt=attempt,
                question=question,
                defaults={
                    'value': json.dumps(formatted_value, ensure_ascii=False),
                }
            )
        return answer, created

    def _is_value_equal(self, old_value, new_value):
        """Проверяет, равны ли значения ответов"""
        if old_value is None and new_value is None:
            return True
        if old_value is None or new_value is None:
            return False

        try:
            old_str = json.dumps(old_value, sort_keys=True, default=str)
            new_str = json.dumps(new_value, sort_keys=True, default=str)
            return old_str == new_str
        except:
            return old_value == new_value

    def format_answer_value(self, question, raw_value):
        """
        Форматирует ответ в структуру [{"order": n, "answer": ..., "score": s, ...}]
        и заполняет score на основе настроек вопроса.
        """
        question_type = question.type.name_slug if question.type else 'text'
        settings = question.get_all_settings()

        if question_type == 'file' and raw_value:
            if hasattr(raw_value, 'name') and hasattr(raw_value, 'size'):
                from django.core.files.storage import default_storage
                import os
                import uuid
                upload_dir = f'answers/form_{self.form_obj.id}'
                file_ext = os.path.splitext(raw_value.name)[1]
                file_name = f"question_{question.id}_{uuid.uuid4().hex}{file_ext}"
                file_path = os.path.join(upload_dir, file_name)
                saved_path = default_storage.save(file_path, raw_value)
                file_info = {
                    'path': saved_path,
                    'original_name': raw_value.name,
                    'size': raw_value.size,
                    'mime_type': raw_value.content_type or '',
                    'uploaded_at': timezone.now().isoformat()
                }
                return [{"order": 1, "answer": file_info, "score": 0}]
            elif isinstance(raw_value, dict) and raw_value.get('path'):
                return [{"order": 1, "answer": raw_value, "score": 0}]
            elif isinstance(raw_value, str) and raw_value:
                return [{"order": 1, "answer": raw_value, "score": 0}]
            else:
                return [{"order": 1, "answer": str(raw_value), "score": 0}]

        scored_items = self._compute_scores_for_question(
            question, raw_value, settings, question_type)

        result = []
        for idx, item in enumerate(scored_items, start=1):
            entry = {
                "order": idx,
                "answer": item.get('answer', ''),
                "score": item.get('score', 0)
            }
            result.append(entry)

        return result

    def _compute_scores_for_question(self, question, raw_value, settings, qtype):
        """
        Возвращает список словарей с ключами 'answer', 'score'.
        Для матрицы возвращает плоский список в порядке (row1,col1), (row1,col2), и т.д.
        """
        if qtype == 'choice':
            return self._score_choice(raw_value, settings)
        elif qtype == 'numeric':
            return self._score_numeric(raw_value, settings)
        elif qtype == 'text':
            return self._score_text(raw_value, settings)
        elif qtype == 'datetime':
            return self._score_datetime(raw_value, settings)
        elif qtype == 'ranking':
            return self._score_ranking(raw_value, settings)
        elif qtype == 'matrix':
            return self._score_matrix(raw_value, settings, question)
        else:
            if raw_value is not None and raw_value != '':
                return [{"answer": str(raw_value), "score": 0}]
            return []

    def _score_choice(self, raw_value, settings):
        variants = self._get_variant_score_map(settings)
        if not variants:
            return []

        if isinstance(raw_value, list):
            items = []
            for val in raw_value:
                if val:
                    items.append(
                        {"answer": val, "score": variants.get(val, 0)})
            return items
        else:
            if raw_value:
                return [{"answer": raw_value, "score": variants.get(raw_value, 0)}]
            return []

    def _score_numeric(self, raw_value, settings):
        correct = self._get_correct_answers_list(settings)

        if not correct:
            if raw_value is not None:
                return [{"answer": str(raw_value), "score": 0}]
            return []

        try:
            user_num = float(raw_value)
        except (TypeError, ValueError):
            return [{"answer": str(raw_value), "score": 0}]

        total_score = 0
        for ca in correct:
            try:
                correct_val = float(ca.get('value', ''))
                if user_num == correct_val:
                    total_score += int(ca.get('score', 0))
            except:
                pass
        return [{"answer": str(raw_value), "score": total_score}]

    def _score_text(self, raw_value, settings):
        correct = self._get_correct_answers_list(settings)
        if not correct:
            if raw_value:
                return [{"answer": str(raw_value), "score": 0}]
            return []

        user_text = str(raw_value).strip().lower() if raw_value else ''
        total_score = 0
        for ca in correct:
            correct_text = str(ca.get('value', '')).strip().lower()
            if user_text == correct_text:
                total_score += int(ca.get('score', 0))
        return [{"answer": str(raw_value), "score": total_score}]

    def _score_datetime(self, raw_value, settings):
        """Проверка правильности ответа для даты/времени с учетом разных форматов"""
        from datetime import datetime

        correct = self._get_correct_answers_list(settings)
        if not correct:
            if raw_value:
                return [{"answer": str(raw_value), "score": 0}]
            return []

        user_normalized = self._normalize_datetime(raw_value)

        total_score = 0
        for ca in correct:
            correct_value = ca.get('value', '')
            correct_normalized = self._normalize_datetime(correct_value)

            if user_normalized and correct_normalized and user_normalized == correct_normalized:
                total_score += int(ca.get('score', 0))

        return [{"answer": str(raw_value), "score": total_score}]

    def _normalize_datetime(self, value):
        """Приводит дату/время к единому формату для сравнения"""
        from datetime import datetime

        if not value:
            return None

        formats = [
            '%Y-%m-%d',
            '%d.%m.%Y',
            '%Y-%m-%dT%H:%M',
            '%Y-%m-%d %H:%M',
            '%d.%m.%Y %H:%M',
            '%Y-%m-%dT%H:%M:%S',
            '%Y-%m-%d %H:%M:%S',
            '%d.%m.%Y %H:%M:%S',
        ]

        for fmt in formats:
            try:
                dt = datetime.strptime(str(value), fmt)
                if 'T' in fmt or ' ' in fmt and ':%S' in fmt:
                    return dt.isoformat()
                elif 'H' in fmt:
                    return dt.strftime('%Y-%m-%d %H:%M')
                else:
                    return dt.strftime('%Y-%m-%d')
            except (ValueError, TypeError):
                continue

        return str(value)

    def _score_ranking(self, raw_value, settings):
        """
        Начисляет баллы за каждый элемент, стоящий на правильной позиции.
        Если в correct_answers заданы веса (score), используем их.
        Иначе начисляем 1 балл за совпадение.
        """
        correct_order_with_scores = self._get_correct_ranking_order_with_scores(
            settings)
        if not correct_order_with_scores:
            user_list = self._extract_ranking_list(raw_value)
            return [{"answer": item, "score": 0} for item in user_list]

        user_list = self._extract_ranking_list(raw_value)
        items = []
        correct_by_position = {}
        for pos, item in enumerate(correct_order_with_scores, start=1):
            correct_by_position[pos] = item

        for idx, user_ans in enumerate(user_list, start=1):
            correct_item = correct_by_position.get(idx, {})
            if correct_item.get('value') == user_ans:
                score = correct_item.get('score', 1)
            else:
                score = 0
            items.append({"answer": user_ans, "score": score})
        return items

    def _get_correct_ranking_order_with_scores(self, settings):
        """
        Возвращает список словарей [{"value": ..., "score": ...}] в правильном порядке
        """
        correct = self._get_correct_answers_list(settings)
        if correct and all('order' in ca for ca in correct):
            sorted_correct = sorted(
                correct, key=lambda x: int(x.get('order', 0)))
            return [{'value': str(ca.get('value', '')), 'score': int(ca.get('score', 1))} for ca in sorted_correct]

        if 'variant_point' in settings:
            try:
                data = json.loads(settings['variant_point'])
                if isinstance(data, list):
                    if all('order' in item for item in data):
                        sorted_items = sorted(
                            data, key=lambda x: int(x.get('order', 0)))
                        return [{'value': item.get('text', ''), 'score': 1} for item in sorted_items if item.get('text')]
                    else:
                        return [{'value': item.get('text', ''), 'score': 1} for item in data if item.get('text')]
            except:
                pass
        return []

    def _extract_ranking_list(self, raw_value):
        """Извлекает список строк из raw_value в том порядке, который указал пользователь."""
        if isinstance(raw_value, list):
            result = []
            for item in raw_value:
                if isinstance(item, dict):
                    result.append(item.get('answer', item.get('text', '')))
                else:
                    result.append(str(item))
            return result
        elif isinstance(raw_value, str) and raw_value:
            try:
                parsed = json.loads(raw_value)
                if isinstance(parsed, list):
                    return [item.get('answer', item.get('text', str(item))) for item in parsed]
            except:
                pass
            return [raw_value]
        return []

    def _score_matrix(self, raw_value, settings, question):
        """
        Возвращает плоский список словарей [{"answer": "...", "score": N}, ...]
        в порядке (row1,col1), (row1,col2), ..., (row2,col1), ...
        """
        rows = self._get_matrix_rows(settings)
        cols = self._get_matrix_columns(settings)
        if not rows or not cols:
            return []

        # Создаем карту ответов из формата {row, column, answer}
        answer_map = {}
        if isinstance(raw_value, list):
            for item in raw_value:
                if isinstance(item, dict):
                    row = item.get('row', '')
                    col = item.get('column', '')
                    ans = item.get('answer', '')
                    if row and col:
                        answer_map[(row, col)] = ans

        correct_map = self._get_matrix_correct_map(settings)

        result = []
        for row in rows:
            for col in cols:
                key = (row, col)
                answer = answer_map.get(key, '')
                correct_info = correct_map.get(key, {})
                score = correct_info.get(
                    'score', 0) if answer == correct_info.get('value', '') else 0
                result.append({
                    'answer': answer,
                    'score': score,
                })

        return result

    def _normalize_matrix_input(self, raw_value, rows, cols):
        """
        Преобразует входные данные матрицы в плоский список из len(rows)*len(cols) элементов
        в порядке: (row1,col1), (row1,col2), ..., (row2,col1), ...
        Если входные данные – список словарей с row/column, они преобразуются в полную матрицу.
        """
        total_cells = len(rows) * len(cols)

        if isinstance(raw_value, list) and all(isinstance(item, dict) for item in raw_value):
            cell_map = {}
            for item in raw_value:
                row = item.get('row', '')
                col = item.get('column', '')
                ans = item.get('answer', '')
                if row and col:
                    cell_map[(row, col)] = ans

            flat = []
            for row in rows:
                for col in cols:
                    ans = cell_map.get((row, col), '')
                    flat.append(ans)
            return flat

        if isinstance(raw_value, list) and len(raw_value) == total_cells:
            return [str(v) if v is not None else '' for v in raw_value]

        if isinstance(raw_value, list):
            result = [str(v) if v is not None else '' for v in raw_value]
            if len(result) < total_cells:
                result.extend([''] * (total_cells - len(result)))
            return result

        return [''] * total_cells

    def _get_matrix_rows(self, settings):
        rows = []
        if 'row' in settings:
            try:
                data = json.loads(settings['row'])
                if isinstance(data, list):
                    rows = [item.get('text', '')
                            for item in data if isinstance(item, dict)]
            except:
                pass
        return rows

    def _get_matrix_columns(self, settings):
        cols = []
        if 'column' in settings:
            try:
                data = json.loads(settings['column'])
                if isinstance(data, list):
                    cols = [item.get('text', '')
                            for item in data if isinstance(item, dict)]
            except:
                pass
        return cols

    def _get_matrix_correct_map(self, settings):
        correct_map = {}
        correct_list = self._get_correct_answers_list(settings)
        for ca in correct_list:
            row = ca.get('row', '')
            col = ca.get('column', '')
            if row and col:
                correct_map[(row, col)] = {
                    'value': ca.get('value', ''),
                    'score': int(ca.get('score', 0))
                }
        return correct_map

    def _get_variant_score_map(self, settings):
        """
        Из variant_point возвращает словарь {текст_варианта: балл}.
        Поддерживает ключи 'points' или 'score'.
        """
        if 'variant_point' not in settings:
            return {}
        try:
            data = json.loads(settings['variant_point'])
            if isinstance(data, list):
                result = {}
                for item in data:
                    text = item.get('text', '')
                    if not text:
                        continue
                    points = item.get('points')
                    if points is None:
                        points = item.get('score', 0)
                    try:
                        result[text] = int(points)
                    except (ValueError, TypeError):
                        result[text] = 0
                return result
        except:
            pass
        return {}

    def _get_correct_answers_list(self, settings):
        """
        Возвращает список правильных ответов из настройки correct_answers.
        Поддерживает ключи 'value' или 'text', а также 'score' или 'points'.
        """
        if 'correct_answers' not in settings:
            return []
        try:
            data = json.loads(settings['correct_answers'])
            if isinstance(data, list):
                normalized = []
                for item in data:
                    if isinstance(item, dict):
                        val = item.get('value')
                        if val is None:
                            val = item.get('text', '')
                        score = item.get('score')
                        if score is None:
                            score = item.get('points', 0)
                        normalized.append(
                            {'value': str(val), 'score': int(score)})
                    else:
                        normalized.append({'value': str(item), 'score': 0})
                return normalized
        except (json.JSONDecodeError, TypeError, AttributeError):
            pass
        return []
