from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.core.files.storage import default_storage
from django.core.paginator import Paginator
from django.http import (
    JsonResponse,
    FileResponse,
    HttpResponseForbidden,
    HttpResponseNotFound,
    HttpResponse
)
from django.views.decorators.http import require_POST
from django.urls import reverse
import json
import mimetypes
from forms.models import Forms, Questions
from .models import Attempts, Answers
from .forms import AnswerForm
from .utils import SurveySessionManager


def serve_attachment(request, question_id):
    """Отдает файл для просмотра в браузере"""
    question = get_object_or_404(Questions, id=question_id)

    if not question.form.is_published() and question.form.user != request.user:
        return HttpResponseForbidden()

    attachment_json = question.get_setting_value('attachment')
    if not attachment_json:
        return HttpResponseNotFound()

    try:
        file_info = json.loads(attachment_json)
        file_path = file_info.get('path')

        if not file_path or not default_storage.exists(file_path):
            return HttpResponseNotFound()

        download = request.GET.get('download', False)
        file = default_storage.open(file_path, 'rb')

        mime_type, _ = mimetypes.guess_type(file_info.get('original_name', ''))
        if not mime_type:
            mime_type = 'application/octet-stream'

        response = FileResponse(file, content_type=mime_type)

        if download:
            response['Content-Disposition'] = f'attachment; filename="{file_info.get("original_name", "file")}"'
        else:
            response['Content-Disposition'] = f'inline; filename="{file_info.get("original_name", "file")}"'

        response['Content-Length'] = file_info.get('size', 0)

        return response
    except Exception as e:
        print(f"Error serving file: {e}")
        return HttpResponseNotFound()


def take_survey(request, unique_link):
    """Страница для прохождения опроса"""
    try:
        form_obj = Forms.objects.get(link=unique_link)
    except Forms.DoesNotExist:
        return render(request, 'answers/survey_not_published.html')

    if not form_obj.link:
        return render(request, 'answers/survey_not_published.html', {'form_obj': form_obj})

    if form_obj.date_end and form_obj.date_end < timezone.now():
        return redirect('answers:survey_expired', unique_link=unique_link)

    if not form_obj.allow_anonymous and not request.user.is_authenticated:
        context = {
            'form_obj': form_obj,
            'page_title': 'Требуется авторизация'
        }
        return render(request, 'answers/require_auth.html', context)

    session_manager = SurveySessionManager(request, form_obj)

    try:
        attempt = session_manager.get_or_create_attempt()
    except PermissionError as e:
        return render(request, 'answers/attempts_limit_reached.html', {
            'form_obj': form_obj,
            'error_message': str(e),
            'max_attempts': form_obj.max_attempts
        })

    existing_answers = {}
    for answer in Answers.objects.filter(attempt=attempt):
        try:
            existing_answers[answer.question_id] = json.loads(answer.value)
        except:
            existing_answers[answer.question_id] = []

    questions = Questions.objects.filter(form=form_obj).order_by('order')

    if request.method == 'POST':
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return handle_ajax_save(request, form_obj, session_manager)
        elif request.POST.get('action') == 'complete':
            return handle_survey_completion(request, form_obj, session_manager)
        elif request.POST.get('action') == 'save_file':
            return handle_file_upload(request, form_obj, session_manager)

    forms = []
    for question in questions:
        initial_value = get_initial_value(existing_answers.get(question.id))
        form = AnswerForm(question=question, prefix=f'q_{question.id}', initial={
                          'answer': initial_value})

        settings = question.get_all_settings()
        attachment_display = None
        if settings.get('attachment') and settings.get('attachment') != 'false':
            try:
                attachment_data = json.loads(settings.get('attachment'))
                if isinstance(attachment_data, dict):
                    attachment_display = {
                        'has_attachment': True,
                        'file_name': attachment_data.get('original_name', 'Файл'),
                        'file_size': attachment_data.get('size', 0),
                        'file_path': attachment_data.get('path', ''),
                        'download_url': reverse('answers:download_question_attachment', args=[question.id]),
                        'view_url': reverse('answers:serve_attachment', args=[question.id]) + '?download=false'
                    }
            except:
                attachment_display = {
                    'has_attachment': True,
                    'file_name': 'Прикрепленный файл',
                    'download_url': reverse('answers:download_question_attachment', args=[question.id]),
                    'view_url': reverse('answers:serve_attachment', args=[question.id]) + '?download=false'
                }

        variants_json = '[]'
        if question.type.name_slug == 'ranking':
            settings = question.get_all_settings()
            if 'variant_point' in settings:
                try:
                    variant_data = json.loads(settings['variant_point'])
                    variant_data.sort(key=lambda x: x.get('order', 0))
                    variants_json = json.dumps(
                        variant_data, ensure_ascii=False)
                except:
                    pass

        scale_left_label = ''
        scale_right_label = ''
        if question.type.name_slug == 'numeric':
            view_type = settings.get('view_type', '1')
            if view_type == '2':  # Шкала
                scale_left_label = settings.get('left_label', '')
                scale_right_label = settings.get('right_label', '')

        forms.append({
            'question': question,
            'form': form,
            'saved_value': existing_answers.get(question.id),
            'has_unsaved': False,
            'attachment': attachment_display,
            'variants_json': variants_json,
            'scale_left_label': scale_left_label,
            'scale_right_label': scale_right_label,
        })

    saved_data = {}
    for q_id, value in existing_answers.items():
        saved_data[str(q_id)] = value

    start_time = timezone.now().isoformat()

    ranking_variants_data = {}
    for item in forms:
        question = item['question']
        if question.type.name_slug == 'ranking':
            settings = question.get_all_settings()
            variants = []
            if 'variant_point' in settings:
                try:
                    variant_data = json.loads(settings['variant_point'])
                    variant_data.sort(key=lambda x: x.get('order', 0))
                    variants = variant_data
                except:
                    pass
            ranking_variants_data[question.id] = variants

    context = {
        'form_obj': form_obj,
        'question_forms': forms,
        'page_title': form_obj.title,
        'start_time': start_time,
        'attempt_id': attempt.id,
        'saved_data': json.dumps(saved_data, ensure_ascii=False),
        'auto_save_enabled': True,
        'ranking_variants_data': json.dumps(ranking_variants_data, ensure_ascii=False),
    }

    return render(request, 'answers/take_survey.html', context)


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


@require_POST
def handle_ajax_save(request, form_obj, session_manager):
    """Обрабатывает AJAX запросы на сохранение ответов"""
    try:
        data = json.loads(request.body)
        question_id = data.get('question_id')
        value = data.get('value')

        if not question_id:
            return JsonResponse({'success': False, 'error': 'question_id required'}, status=400)

        question = get_object_or_404(Questions, id=question_id, form=form_obj)
        question_type = question.type.name_slug if question.type else 'text'

        if question_type == 'numeric' and value is not None:
            settings = question.get_all_settings()
            min_val = settings.get('min')
            max_val = settings.get('max')
            integer_only = settings.get(
                'integer_only', 'true').lower() == 'true'

            try:
                num_value = float(value)

                if integer_only and num_value != int(num_value):
                    return JsonResponse({'success': False, 'error': 'Число должно быть целым'}, status=400)

                if min_val and min_val != '':
                    try:
                        min_float = float(min_val)
                        if num_value < min_float:
                            max_display = max_val if max_val and max_val != '' else '∞'
                            return JsonResponse({'success': False, 'error': f'Число должно находиться в диапазоне [{min_float}, {max_display}]'}, status=400)
                    except (ValueError, TypeError):
                        pass

                if max_val and max_val != '':
                    try:
                        max_float = float(max_val)
                        if num_value > max_float:
                            min_display = min_val if min_val and min_val != '' else '-∞'
                            return JsonResponse({'success': False, 'error': f'Число должно находиться в диапазоне [{min_display}, {max_float}]'}, status=400)
                    except (ValueError, TypeError):
                        pass

            except (ValueError, TypeError):
                return JsonResponse({'success': False, 'error': 'Введите корректное число'}, status=400)

        answer, created = session_manager.save_answer(question, value)

        return JsonResponse({
            'success': True,
            'saved_at': timezone.now().isoformat(),
            'created': created,
            'answer_id': answer.id,
            'message': 'Ответ сохранен'
        })
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON'}, status=400)
    except Questions.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Question not found'}, status=404)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@require_POST
def handle_file_upload(request, form_obj, session_manager):
    """Обрабатывает загрузку файлов"""
    try:
        question_id = request.POST.get('question_id')
        if not question_id or 'file' not in request.FILES:
            return JsonResponse({'success': False, 'error': 'No file provided'}, status=400)

        question = get_object_or_404(Questions, id=question_id, form=form_obj)
        uploaded_file = request.FILES['file']

        if uploaded_file.size > 10 * 1024 * 1024:
            return JsonResponse({'success': False, 'error': 'File too large (max 10MB)'}, status=400)

        answer, created = session_manager.save_answer(question, uploaded_file)

        answers_list = json.loads(answer.value)
        file_info = answers_list[0].get('answer', {}) if answers_list else {}

        return JsonResponse({
            'success': True,
            'file_info': {
                'name': file_info.get('original_name'),
                'size': file_info.get('size'),
                'url': reverse('answers:download_answer_file', args=[answer.id]),
                'answer_id': answer.id
            },
            'message': 'Файл загружен'
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


def handle_survey_completion(request, form_obj, session_manager):
    """Обрабатывает завершение опроса"""
    try:
        attempt = session_manager.complete_attempt()
        return redirect('answers:survey_thank_you', unique_link=form_obj.link)

    except Exception as e:
        import traceback
        traceback.print_exc()
        messages.error(request, f'Ошибка при завершении опроса: {str(e)}')
        return redirect('answers:take_survey', unique_link=form_obj.link)


@require_POST
def save_answer_ajax(request, unique_link):
    """Отдельный эндпоинт для сохранения ответа (альтернативный метод)"""
    try:
        form_obj = get_object_or_404(Forms, link=unique_link)
        session_manager = SurveySessionManager(request, form_obj)

        data = json.loads(request.body)
        question_id = data.get('question_id')
        value = data.get('value')

        question = get_object_or_404(Questions, id=question_id, form=form_obj)
        answer, created = session_manager.save_answer(question, value)

        return JsonResponse({
            'success': True,
            'saved_at': timezone.now().isoformat(),
            'answer_id': answer.id
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@require_POST
def upload_file_ajax(request, unique_link):
    """Отдельный эндпоинт для загрузки файла"""
    try:
        form_obj = get_object_or_404(Forms, link=unique_link)
        session_manager = SurveySessionManager(request, form_obj)

        question_id = request.POST.get('question_id')
        if not question_id or 'file' not in request.FILES:
            return JsonResponse({'success': False, 'error': 'No file provided'}, status=400)

        question = get_object_or_404(Questions, id=question_id, form=form_obj)
        uploaded_file = request.FILES['file']

        answer, created = session_manager.save_answer(question, uploaded_file)

        return JsonResponse({
            'success': True,
            'file_url': reverse('answers:download_answer_file', args=[answer.id]),
            'answer_id': answer.id
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@require_POST
def clear_answer_ajax(request, unique_link):
    """Очищает ответ на вопрос"""
    try:
        form_obj = get_object_or_404(Forms, link=unique_link)
        session_manager = SurveySessionManager(request, form_obj)

        data = json.loads(request.body)
        question_id = data.get('question_id')

        attempt = session_manager.get_attempt()
        if attempt:
            Answers.objects.filter(
                attempt=attempt, question_id=question_id).delete()

        return JsonResponse({'success': True, 'message': 'Ответ очищен'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@require_POST
def save_all_answers_ajax(request, unique_link):
    """Сохраняет только измененные ответы"""
    try:
        form_obj = get_object_or_404(Forms, link=unique_link)
        session_manager = SurveySessionManager(request, form_obj)

        if request.FILES:
            for key, uploaded_file in request.FILES.items():
                if key.startswith('file_'):
                    question_id = key.replace('file_', '')
                    try:
                        question = Questions.objects.get(
                            id=question_id, form=form_obj)
                        session_manager.save_answer(question, uploaded_file)

                        attempt = session_manager.get_attempt()
                        if attempt:
                            answer = Answers.objects.filter(
                                attempt=attempt, question=question).first()
                            if answer:
                                return JsonResponse({
                                    'success': True,
                                    'message': 'Файл загружен',
                                    'answer_id': answer.id
                                })
                    except Questions.DoesNotExist:
                        continue

            return JsonResponse({
                'success': True,
                'message': 'Файл обработан'
            })

        data = json.loads(request.body)
        answers_data = data.get('answers', {})

        saved_count = 0
        updated_count = 0

        for question_id, value in answers_data.items():
            try:
                question = Questions.objects.get(id=question_id, form=form_obj)

                attempt = session_manager.get_attempt()
                if attempt:
                    existing_answer = Answers.objects.filter(
                        attempt=attempt, question=question).first()

                    current_value = None
                    if existing_answer and existing_answer.value:
                        try:
                            current_value = json.loads(existing_answer.value)
                        except:
                            current_value = existing_answer.value

                    if answers_equal(current_value, value):
                        continue

                    session_manager.save_answer(question, value)
                    updated_count += 1
                else:
                    session_manager.save_answer(question, value)
                    saved_count += 1

            except Questions.DoesNotExist:
                continue

        return JsonResponse({
            'success': True,
            'saved_count': saved_count,
            'updated_count': updated_count,
            'message': f'Сохранено {saved_count + updated_count} ответов'
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


def answers_equal(current_value, new_value):
    """Сравнивает два значения ответа"""
    if current_value is None and new_value is None:
        return True
    if current_value is None or new_value is None:
        return False

    try:
        current_str = json.dumps(current_value, sort_keys=True, default=str)
        new_str = json.dumps(new_value, sort_keys=True, default=str)
        return current_str == new_str
    except:
        return current_value == new_value


def get_attempt_status(request, unique_link):
    """Получает статус текущей попытки"""
    try:
        form_obj = get_object_or_404(Forms, link=unique_link)
        session_manager = SurveySessionManager(request, form_obj)

        attempt = session_manager.get_attempt()
        if not attempt:
            return JsonResponse({'success': False, 'error': 'No active attempt'}, status=404)

        answers_count = Answers.objects.filter(attempt=attempt).count()
        questions_count = Questions.objects.filter(form=form_obj).count()

        return JsonResponse({
            'success': True,
            'attempt_id': attempt.id,
            'created_at': attempt.date_created.isoformat(),
            'answers_count': answers_count,
            'questions_count': questions_count,
            'progress': int((answers_count / questions_count) * 100) if questions_count else 0,
            'is_complete': attempt.is_complete
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


def survey_expired(request, unique_link):
    """Страница истекшего опроса"""
    form_obj = get_object_or_404(Forms, link=unique_link)
    context = {
        'form_obj': form_obj,
        'page_title': 'Опрос завершен'
    }
    return render(request, 'answers/survey_expired.html', context)


def survey_thank_you(request, unique_link):
    """Страница благодарности"""
    form_obj = get_object_or_404(Forms, link=unique_link)
    context = {
        'form_obj': form_obj,
        'page_title': 'Спасибо за участие'
    }
    return render(request, 'answers/survey_thank_you.html', context)


def survey_preview(request, form_id):
    """Предпросмотр опроса (для автора)"""
    form_obj = get_object_or_404(Forms, id=form_id)

    if request.user != form_obj.user:
        messages.error(
            request, 'У вас нет доступа к предпросмотру этого опроса')
        return redirect('forms:my_forms')

    questions = Questions.objects.filter(form=form_obj).order_by('order')

    forms = []
    for question in questions:
        form = AnswerForm(question=question, prefix=f'q_{question.id}')
        forms.append({
            'question': question,
            'form': form,
        })

    context = {
        'form_obj': form_obj,
        'question_forms': forms,
        'page_title': f'Предпросмотр: {form_obj.title}',
        'preview_mode': True,
    }

    return render(request, 'answers/take_survey.html', context)


def download_question_attachment(request, question_id):
    """Скачивание файла, прикрепленного к вопросу"""
    question = get_object_or_404(Questions, id=question_id)

    # Проверяем права доступа
    if not question.form.is_published() and question.form.user != request.user:
        return HttpResponseForbidden()

    attachment_json = question.get_setting_value('attachment')
    if not attachment_json:
        return HttpResponseNotFound()

    try:
        file_info = json.loads(attachment_json)
        file_path = file_info.get('path')

        if not file_path or not default_storage.exists(file_path):
            return HttpResponseNotFound()

        file = default_storage.open(file_path, 'rb')

        mime_type, _ = mimetypes.guess_type(file_info.get('original_name', ''))
        if not mime_type:
            mime_type = 'application/octet-stream'

        response = FileResponse(file, content_type=mime_type)
        response['Content-Disposition'] = f'inline; filename="{file_info.get("original_name", "file")}"'
        response['Content-Length'] = file_info.get('size', 0)

        return response
    except Exception as e:
        print(f"Error serving file: {e}")
        return HttpResponseNotFound()


def download_answer_file(request, answer_id, file_index=0):
    """Скачивание файла из ответа"""
    answer = get_object_or_404(Answers, id=answer_id)
    attempt = answer.attempt

    if request.user.is_authenticated:
        if attempt.user != request.user and attempt.form.user != request.user:
            return HttpResponseForbidden()

    try:
        answers_list = json.loads(answer.value)
        if file_index >= len(answers_list):
            return HttpResponseNotFound()

        answer_data = answers_list[file_index]
        file_info = answer_data.get('answer')

        if isinstance(file_info, str):
            try:
                file_info = json.loads(file_info)
            except:
                return HttpResponseNotFound()

        file_path = file_info.get('path')
        if not file_path or not default_storage.exists(file_path):
            return HttpResponseNotFound()

        file = default_storage.open(file_path, 'rb')

        mime_type, _ = mimetypes.guess_type(file_info.get('original_name', ''))
        if not mime_type:
            mime_type = 'application/octet-stream'

        response = FileResponse(file, content_type=mime_type)
        response['Content-Disposition'] = f'inline; filename="{file_info.get("original_name", "file")}"'
        response['Content-Length'] = file_info.get('size', 0)

        return response
    except Exception as e:
        print(f"Error serving answer file: {e}")
        return HttpResponseNotFound()


@login_required
def my_responses(request):
    """Список ответов пользователя с фильтрацией и сортировкой"""
    attempts_list = Attempts.objects.filter(
        user=request.user,
        is_complete=True
    ).select_related('form').prefetch_related('answers_set__question')

    search_query = request.GET.get('search', '').strip()
    if search_query:
        attempts_list = attempts_list.filter(
            form__title__icontains=search_query)

    date_filter = request.GET.get('date', 'all')
    if date_filter == 'today':
        today = timezone.now().date()
        attempts_list = attempts_list.filter(date_created__date=today)
    elif date_filter == 'week':
        week_ago = timezone.now() - timezone.timedelta(days=7)
        attempts_list = attempts_list.filter(date_created__gte=week_ago)
    elif date_filter == 'month':
        month_ago = timezone.now() - timezone.timedelta(days=30)
        attempts_list = attempts_list.filter(date_created__gte=month_ago)

    file_filter = request.GET.get('has_files', 'all')
    if file_filter == 'with_files':
        from django.db.models import Q
        attempts_with_files = []
        for attempt in attempts_list:
            has_file = False
            for answer in attempt.answers_set.all():
                try:
                    value = json.loads(answer.value)
                    if isinstance(value, list) and len(value) > 0:
                        first_item = value[0]
                        answer_value = first_item.get('answer', {})
                        if isinstance(answer_value, dict) and answer_value.get('path'):
                            has_file = True
                            break
                except:
                    pass
            if has_file:
                attempts_with_files.append(attempt.id)
        attempts_list = attempts_list.filter(id__in=attempts_with_files)
    elif file_filter == 'without_files':
        attempts_without_files = []
        for attempt in attempts_list:
            has_file = False
            for answer in attempt.answers_set.all():
                try:
                    value = json.loads(answer.value)
                    if isinstance(value, list) and len(value) > 0:
                        first_item = value[0]
                        answer_value = first_item.get('answer', {})
                        if isinstance(answer_value, dict) and answer_value.get('path'):
                            has_file = True
                            break
                except:
                    pass
            if not has_file:
                attempts_without_files.append(attempt.id)
        attempts_list = attempts_list.filter(id__in=attempts_without_files)

    sort_by = request.GET.get('sort', 'date_created_desc')
    if sort_by == 'date_created_asc':
        attempts_list = attempts_list.order_by('date_created')
    elif sort_by == 'date_created_desc':
        attempts_list = attempts_list.order_by('-date_created')
    elif sort_by == 'title_asc':
        attempts_list = attempts_list.order_by('form__title')
    elif sort_by == 'title_desc':
        attempts_list = attempts_list.order_by('-form__title')

    for attempt in attempts_list:
        attempt.answers_with_files = []
        attempt.answers_preview = []
        attempt.answers_count = attempt.answers_set.count()

        for answer in attempt.answers_set.all().order_by('question__order'):
            try:
                value = json.loads(answer.value)
                if isinstance(value, list) and len(value) > 0:
                    first_item = value[0]
                    answer_value = first_item.get('answer', {})

                    if isinstance(answer_value, dict) and answer_value.get('path'):
                        attempt.answers_with_files.append({
                            'answer_id': answer.id,
                            'question': answer.question.get_text(),
                            'question_order': answer.question.order,
                            'file_info': answer_value
                        })

                    answer_text = format_answer_preview(answer.question, value)
                    attempt.answers_preview.append({
                        'question': answer.question.get_text(),
                        'answer': answer_text
                    })
            except (json.JSONDecodeError, AttributeError, KeyError):
                pass

    paginator = Paginator(attempts_list, 9)
    page_number = request.GET.get('page')
    attempts = paginator.get_page(page_number)

    context = {
        'attempts': attempts,
        'page_title': 'Мои ответы',
        'search_query': search_query,
        'date_filter': date_filter,
        'file_filter': file_filter,
        'sort_by': sort_by,
    }

    return render(request, 'answers/my_responses.html', context)


def format_answer_preview(question, answer_data):
    """Форматирует ответ для предпросмотра"""
    if not answer_data or not isinstance(answer_data, list):
        return "Нет ответа"

    question_type = question.type.name_slug if question.type else 'text'

    if question_type == 'file':
        return "📎 Файл"
    elif question_type == 'choice':
        answers = [item.get('answer', '')
                   for item in answer_data if item.get('answer')]
        return ", ".join(answers) if answers else "Нет ответа"
    elif question_type == 'ranking':
        answers = [
            f"{item.get('order', 0)}. {item.get('answer', '')}" for item in answer_data]
        return " | ".join(answers) if answers else "Нет ответа"
    elif question_type == 'matrix':
        filled = sum(1 for item in answer_data if item.get('answer'))
        return f"Матрица ({filled} ответов)"
    else:
        return answer_data[0].get('answer', 'Нет ответа') if answer_data else "Нет ответа"


@login_required
def response_detail(request, attempt_id):
    """Детальный просмотр ответов с выбором формата"""
    attempt = get_object_or_404(
        Attempts, id=attempt_id, user=request.user, is_complete=True)
    answers = Answers.objects.filter(attempt=attempt).select_related(
        'question').order_by('question__order')

    answers_data = []
    for answer in answers:
        question = answer.question
        question_type = question.type.name_slug if question.type else 'text'
        settings = question.get_all_settings()

        raw_value = []
        formatted_value = ""
        try:
            raw_value = json.loads(answer.value) if answer.value else []
        except:
            raw_value = []

        if question_type == 'choice':
            choices = []
            for item in raw_value:
                if item.get('answer'):
                    choices.append(item.get('answer'))
            formatted_value = ", ".join(choices) if choices else "Нет ответа"

        elif question_type == 'ranking':
            ranking_items = []
            for item in sorted(raw_value, key=lambda x: x.get('order', 0)):
                if item.get('answer'):
                    ranking_items.append(
                        f"{item.get('order', 0)}. {item.get('answer')}")
            formatted_value = " → ".join(
                ranking_items) if ranking_items else "Нет ответа"

        elif question_type == 'matrix':
            matrix_data = {}
            for item in raw_value:
                if item.get('answer'):
                    matrix_data[f"{item.get('row', '')} → {item.get('column', '')}"] = item.get(
                        'answer')
            formatted_value = json.dumps(
                matrix_data, ensure_ascii=False, indent=2) if matrix_data else "Нет ответа"

        elif question_type == 'numeric':
            if raw_value and len(raw_value) > 0:
                formatted_value = str(raw_value[0].get('answer', 'Нет ответа'))
            else:
                formatted_value = "Нет ответа"

        elif question_type == 'datetime':
            if raw_value and len(raw_value) > 0:
                formatted_value = str(raw_value[0].get('answer', 'Нет ответа'))
            else:
                formatted_value = "Нет ответа"

        elif question_type == 'file':
            files = []
            for item in raw_value:
                file_info = item.get('answer', {})
                if isinstance(file_info, dict) and file_info.get('path'):
                    files.append({
                        'name': file_info.get('original_name', 'Файл'),
                        'size': file_info.get('size', 0),
                        'answer_id': answer.id,
                        'file_index': raw_value.index(item)
                    })
            if files:
                formatted_value = files
            else:
                formatted_value = "Нет файлов"

        elif question_type == 'text':
            if raw_value and len(raw_value) > 0:
                formatted_value = raw_value[0].get('answer', 'Нет ответа')
            else:
                formatted_value = "Нет ответа"

        else:
            if raw_value and len(raw_value) > 0:
                formatted_value = str(raw_value[0].get('answer', 'Нет ответа'))
            else:
                formatted_value = "Нет ответа"

        answers_data.append({
            'id': answer.id,
            'question_id': question.id,
            'question_text': question.get_text(),
            'question_type': question_type,
            'question_type_display': question.type.name if question.type else 'Текстовое поле',
            'question_order': question.order,
            'raw_value': raw_value,
            'formatted_value': formatted_value,
            'settings': settings,
        })

    export_formats = [
        {'value': 'html',
            'label': 'HTML (для печати)', 'icon': 'bi-filetype-html'},
        {'value': 'json',
            'label': 'JSON (структурированные данные)', 'icon': 'bi-filetype-json'},
        {'value': 'csv', 'label': 'CSV (таблица)', 'icon': 'bi-filetype-csv'},
        {'value': 'text', 'label': 'Текстовый файл', 'icon': 'bi-filetype-txt'},
        {'value': 'pdf', 'label': 'PDF документ', 'icon': 'bi-filetype-pdf'},
    ]

    context = {
        'attempt': attempt,
        'answers_data': answers_data,
        'form_obj': attempt.form,
        'export_formats': export_formats,
        'page_title': f'Ответы на опрос: {attempt.form.title}',
        'total_answers': len(answers_data),
    }

    return render(request, 'answers/response_detail.html', context)


@login_required
def export_response(request, attempt_id, format):
    """Экспорт ответов в выбранном формате"""
    attempt = get_object_or_404(
        Attempts, id=attempt_id, user=request.user, is_complete=True)
    answers = Answers.objects.filter(attempt=attempt).select_related(
        'question').order_by('question__order')

    answers_export = []
    for answer in answers:
        question = answer.question
        question_type = question.type.name_slug if question.type else 'text'

        try:
            raw_value = json.loads(answer.value) if answer.value else []
        except:
            raw_value = []

        if question_type == 'choice':
            choices = [item.get('answer', '')
                       for item in raw_value if item.get('answer')]
            export_value = ", ".join(choices)
        elif question_type == 'ranking':
            ranking_items = [f"{item.get('order', 0)}. {item.get('answer', '')}" for item in sorted(
                raw_value, key=lambda x: x.get('order', 0))]
            export_value = " → ".join(ranking_items)
        elif question_type == 'matrix':
            matrix_items = [
                f"{item.get('row', '')} → {item.get('column', '')}: {item.get('answer', '')}" for item in raw_value]
            export_value = "\n".join(matrix_items)
        elif question_type == 'file':
            files = [item.get('answer', {}).get('original_name', 'Файл')
                     for item in raw_value if item.get('answer', {}).get('path')]
            export_value = ", ".join(files)
        else:
            export_value = raw_value[0].get('answer', '') if raw_value else ''

        answers_export.append({
            'question_order': question.order,
            'question_text': question.get_text(),
            'question_type': question_type,
            'answer': export_value,
        })

    if format == 'json':
        return export_as_json(attempt, answers_export)
    elif format == 'csv':
        return export_as_csv(attempt, answers_export)
    elif format == 'text':
        return export_as_text(attempt, answers_export)
    elif format == 'html':
        return export_as_html(attempt, answers_export)
    elif format == 'pdf':
        return export_as_pdf(attempt, answers_export)
    else:
        messages.error(request, f'Неподдерживаемый формат: {format}')
        return redirect('answers:response_detail', attempt_id=attempt_id)


def export_as_json(attempt, answers_export):
    """Экспорт в JSON"""
    data = {
        'form_title': attempt.form.title,
        'form_id': attempt.form.id,
        'date_created': attempt.date_created.isoformat(),
        'user': attempt.user.username if attempt.user else 'Аноним',
        'answers': answers_export,
    }

    response = HttpResponse(
        json.dumps(data, ensure_ascii=False, indent=2),
        content_type='application/json'
    )
    response['Content-Disposition'] = f'attachment; filename="response_{attempt.form.id}_{attempt.id}.json"'
    return response


def export_as_csv(attempt, answers_export):
    """Экспорт в CSV"""
    import csv

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="response_{attempt.form.id}_{attempt.id}.csv"'

    writer = csv.writer(response)
    writer.writerow(['Номер вопроса', 'Текст вопроса', 'Тип вопроса', 'Ответ'])

    for item in answers_export:
        writer.writerow([
            item['question_order'],
            item['question_text'],
            item['question_type'],
            item['answer']
        ])

    return response


def export_as_text(attempt, answers_export):
    """Экспорт в текстовый файл"""
    lines = []
    lines.append("=" * 60)
    lines.append(f"Опрос: {attempt.form.title}")
    lines.append(
        f"Дата прохождения: {attempt.date_created.strftime('%d.%m.%Y %H:%M:%S')}")
    lines.append(
        f"Пользователь: {attempt.user.username if attempt.user else 'Аноним'}")
    lines.append("=" * 60)
    lines.append("")

    for item in answers_export:
        lines.append(f"\n{'-' * 40}")
        lines.append(
            f"Вопрос {item['question_order']} [{item['question_type']}]:")
        lines.append(f"{item['question_text']}")
        lines.append(f"\nОтвет:")
        lines.append(f"{item['answer']}")
        lines.append("")

    lines.append("=" * 60)
    lines.append("Конец документа")

    response = HttpResponse('\n'.join(lines), content_type='text/plain')
    response['Content-Disposition'] = f'attachment; filename="response_{attempt.form.id}_{attempt.id}.txt"'
    return response


def export_as_html(attempt, answers_export):
    """Экспорт в HTML (для печати)"""
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>Ответы на опрос: {attempt.form.title}</title>
        <style>
            body {{
                font-family: Arial, sans-serif;
                margin: 40px;
                line-height: 1.6;
            }}
            .header {{
                text-align: center;
                margin-bottom: 30px;
                padding-bottom: 20px;
                border-bottom: 2px solid #333;
            }}
            .header h1 {{
                margin: 0;
                color: #333;
            }}
            .info {{
                background: #f5f5f5;
                padding: 15px;
                margin-bottom: 30px;
                border-radius: 5px;
            }}
            .answer-item {{
                margin-bottom: 25px;
                padding: 15px;
                border: 1px solid #ddd;
                border-radius: 5px;
                page-break-inside: avoid;
            }}
            .question-text {{
                font-weight: bold;
                margin-bottom: 10px;
                color: #0066cc;
            }}
            .question-meta {{
                font-size: 12px;
                color: #666;
                margin-bottom: 10px;
            }}
            .answer {{
                background: #f9f9f9;
                padding: 10px;
                border-left: 3px solid #0066cc;
                margin-top: 10px;
                white-space: pre-wrap;
            }}
            .footer {{
                text-align: center;
                margin-top: 30px;
                padding-top: 20px;
                border-top: 1px solid #ddd;
                font-size: 12px;
                color: #666;
            }}
            @media print {{
                body {{
                    margin: 20px;
                }}
                .answer-item {{
                    page-break-inside: avoid;
                }}
            }}
        </style>
    </head>
    <body>
        <div class="header">
            <h1>{attempt.form.title}</h1>
            <p>Результаты прохождения опроса</p>
        </div>
        
        <div class="info">
            <strong>Дата прохождения:</strong> {attempt.date_created.strftime('%d.%m.%Y %H:%M:%S')}<br>
            <strong>Пользователь:</strong> {attempt.user.username if attempt.user else 'Аноним'}<br>
            <strong>Всего ответов:</strong> {len(answers_export)}
        </div>
    """

    for item in answers_export:
        html_content += f"""
        <div class="answer-item">
            <div class="question-meta">
                Вопрос {item['question_order']} • Тип: {item['question_type']}
            </div>
            <div class="question-text">
                {item['question_text']}
            </div>
            <div class="answer">
                <strong>Ответ:</strong><br>
                {item['answer'].replace(chr(10), '<br>')}
            </div>
        </div>
        """

    html_content += """
        <div class="footer">
            Документ сгенерирован автоматически • {date}
        </div>
    </body>
    </html>
    """.replace('{date}', timezone.now().strftime('%d.%m.%Y %H:%M:%S'))

    response = HttpResponse(html_content, content_type='text/html')
    response['Content-Disposition'] = f'inline; filename="response_{attempt.form.id}_{attempt.id}.html"'
    return response


def export_as_pdf(attempt, answers_export):
    """Экспорт в PDF (используем reportlab)"""
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import cm
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
        from reportlab.lib import colors

        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="response_{attempt.form.id}_{attempt.id}.pdf"'

        doc = SimpleDocTemplate(response, pagesize=A4,
                                rightMargin=2*cm, leftMargin=2*cm,
                                topMargin=2*cm, bottomMargin=2*cm)

        styles = getSampleStyleSheet()
        story = []

        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=16,
            alignment=1,
            spaceAfter=30
        )
        story.append(Paragraph(f"Опрос: {attempt.form.title}", title_style))
        story.append(Spacer(1, 12))

        info_style = styles['Normal']
        story.append(Paragraph(
            f"<b>Дата прохождения:</b> {attempt.date_created.strftime('%d.%m.%Y %H:%M:%S')}", info_style))
        story.append(Paragraph(
            f"<b>Пользователь:</b> {attempt.user.username if attempt.user else 'Аноним'}", info_style))
        story.append(
            Paragraph(f"<b>Всего ответов:</b> {len(answers_export)}", info_style))
        story.append(Spacer(1, 20))

        for idx, item in enumerate(answers_export, 1):
            question_style = ParagraphStyle(
                'QuestionStyle',
                parent=styles['Heading3'],
                fontSize=12,
                textColor=colors.HexColor('#0066cc'),
                spaceAfter=6
            )
            story.append(Paragraph(
                f"Вопрос {item['question_order']}: {item['question_text']}", question_style))

            story.append(
                Paragraph(f"<i>Тип: {item['question_type']}</i>", styles['Italic']))
            story.append(Spacer(1, 6))

            answer_style = ParagraphStyle(
                'AnswerStyle',
                parent=styles['Normal'],
                fontSize=11,
                leftIndent=20,
                backColor=colors.HexColor('#f9f9f9'),
                borderPadding=10,
                spaceAfter=20
            )
            story.append(Paragraph(
                f"<b>Ответ:</b><br/>{item['answer'].replace(chr(10), '<br/>')}", answer_style))
            story.append(Spacer(1, 10))

        doc.build(story)
        return response

    except ImportError:
        messages.warning(
            None, 'PDF экспорт требует установки reportlab. Возвращаем HTML версию.')
        return export_as_html(attempt, answers_export)
