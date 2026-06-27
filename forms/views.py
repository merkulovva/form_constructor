from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.core.files.storage import default_storage
from .models import (
    Forms,
    Templates,
    Types,
    Questions,
    Settings,
    QuestionSettings,
    TypeSettings,
    QuestionLogic
)
from .forms import FormsCreateForm
from django.http import JsonResponse, HttpResponse
import json
import uuid
from django.db import transaction, models
from django.views.decorators.http import require_POST
import qrcode
import qrcode.constants
from io import BytesIO
from django.urls import reverse


@login_required
@require_POST
def update_max_attempts(request, form_id):
    """Обновляет максимальное количество попыток для опроса"""
    try:
        form_obj = get_object_or_404(Forms, id=form_id, user=request.user)
        max_attempts = request.POST.get('max_attempts')

        if max_attempts is not None:
            form_obj.max_attempts = int(max_attempts)
            form_obj.save(update_fields=['max_attempts'])

            if form_obj.max_attempts == 0:
                message = 'Количество попыток изменено: без ограничений'
            else:
                message = f'Количество попыток изменено: {form_obj.max_attempts}'

            messages.success(request, message)
        else:
            messages.error(request, 'Не указано количество попыток')

        return redirect('forms:my_forms')
    except Exception as e:
        messages.error(request, f'Ошибка: {str(e)}')
        return redirect('forms:my_forms')


@login_required
@require_POST
def update_anonymous_settings(request, form_id):
    """Обновляет настройки анонимного прохождения"""
    try:
        form_obj = get_object_or_404(Forms, id=form_id, user=request.user)
        allow_anonymous = request.POST.get('allow_anonymous') == 'on'

        form_obj.allow_anonymous = allow_anonymous
        form_obj.save(update_fields=['allow_anonymous'])

        if allow_anonymous:
            message = 'Анонимное прохождение включено'
        else:
            message = 'Анонимное прохождение отключено (только авторизованные)'

        messages.success(request, message)
        return redirect('forms:my_forms')
    except Exception as e:
        messages.error(request, f'Ошибка: {str(e)}')
        return redirect('forms:my_forms')


@login_required
@require_POST
def save_logic_settings(request, form_id):
    """Сохраняет настройки отображения логики"""
    try:
        form_obj = get_object_or_404(Forms, id=form_id, user=request.user)
        data = json.loads(request.body)

        if 'show_all_on_start' in data:
            if not form_obj.logic_settings:
                form_obj.logic_settings = {}
            form_obj.logic_settings['show_all_on_start'] = data['show_all_on_start']
            form_obj.save(update_fields=['logic_settings'])

        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
def edit_question_logic(request, form_id):
    """Страница настройки логики переходов между вопросами"""
    from .models import QuestionLogic
    import json

    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)
    questions = Questions.objects.filter(
        form=form_obj).select_related('type').order_by('order')
    logics = QuestionLogic.objects.filter(form=form_obj).select_related(
        'source_question', 'target_question')
    for logic in logics:
        logic.condition_display_list = logic.get_condition_display_list()

    logics_by_source = {}
    for logic in logics:
        source_id = logic.source_question_id
        if source_id not in logics_by_source:
            logics_by_source[source_id] = []
        logics_by_source[source_id].append(logic)

    questions_data = []
    for q in questions:
        settings = q.get_all_settings()
        question_type = q.type.name_slug if q.type else 'text'

        variants = []
        if question_type == 'choice' and 'variant_point' in settings:
            try:
                variants_data = json.loads(settings['variant_point'])
                variants = [v.get('text', '')
                            for v in variants_data if v.get('text')]
            except Exception as e:
                print(
                    f"DEBUG: Error parsing variants for question {q.id}: {e}")
                variants = []

        question_logics = []
        for logic in logics_by_source.get(q.id, []):
            condition_values = []
            if logic.condition_value:
                try:
                    cond_list = json.loads(logic.condition_value)
                    condition_values = [c.get('value', '')
                                        for c in cond_list if c.get('value')]
                except:
                    condition_values = [
                        logic.condition_value] if logic.condition_value else []

            question_logics.append({
                'id': logic.id,
                'target_question': {
                    'id': logic.target_question.id,
                    'order': logic.target_question.order,
                    'text': logic.target_question.get_text()
                },
                'condition_values': condition_values,
                'condition_type': logic.condition_type,
                'action': logic.action,
            })

        questions_data.append({
            'id': q.id,
            'text': settings.get('text', 'Вопрос без текста'),
            'type': question_type,
            'order': q.order,
            'variants': variants,
            'has_logic': q.id in logics_by_source,
            'logics': question_logics
        })

    context = {
        'form_obj': form_obj,
        'questions': questions_data,
        'page_title': f'Настройка логики переходов - {form_obj.title}',
    }

    return render(request, 'forms/edit_question_logic.html', context)


@login_required
@require_POST
def save_question_logic(request, form_id):
    """Сохраняет правило логики перехода"""
    try:
        form_obj = get_object_or_404(Forms, id=form_id, user=request.user)

        source_question_id = request.POST.get('source_question')
        target_question_id = request.POST.get('target_question')
        condition_type = request.POST.get('condition_type', 'equals')
        condition_values = request.POST.getlist('condition_values[]')
        action = request.POST.get('action', 'show')
        logic_id = request.POST.get('logic_id')

        if not source_question_id or not target_question_id:
            return JsonResponse({'success': False, 'error': 'Не указаны вопросы'}, status=400)

        source_question = get_object_or_404(
            Questions, id=source_question_id, form=form_obj)
        target_question = get_object_or_404(
            Questions, id=target_question_id, form=form_obj)

        if source_question.order >= target_question.order:
            return JsonResponse({
                'success': False,
                'error': 'Целевой вопрос должен следовать после исходного'
            }, status=400)

        condition_value = None
        if condition_values and condition_values[0]:
            if len(condition_values) == 1:
                condition_value = json.dumps(
                    [{'value': v, 'type': condition_type} for v in condition_values])
            else:
                condition_value = json.dumps(
                    [{'value': v, 'type': condition_type} for v in condition_values])

        if logic_id:
            logic = get_object_or_404(
                QuestionLogic, id=logic_id, form=form_obj)
            logic.source_question = source_question
            logic.target_question = target_question
            logic.condition_value = condition_value
            logic.condition_type = condition_type
            logic.action = action
            logic.save()
        else:
            QuestionLogic.objects.create(
                form=form_obj,
                source_question=source_question,
                target_question=target_question,
                condition_value=condition_value,
                condition_type=condition_type,
                action=action,
                order=QuestionLogic.objects.filter(form=form_obj).count()
            )

        return JsonResponse({'success': True, 'message': 'Правило сохранено'})

    except Exception as e:
        import traceback
        traceback.print_exc()
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
@require_POST
def delete_question_logic(request, form_id, logic_id):
    """Удаляет правило логики"""
    try:
        form_obj = get_object_or_404(Forms, id=form_id, user=request.user)
        logic = get_object_or_404(QuestionLogic, id=logic_id, form=form_obj)
        logic.delete()
        return JsonResponse({'success': True, 'message': 'Правило удалено'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
def preview_question_logic(request, form_id):
    """Предпросмотр логики переходов (JSON)"""
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)
    logics = QuestionLogic.objects.filter(form=form_obj).select_related(
        'source_question', 'target_question')

    logic_data = {}
    for logic in logics:
        source_id = logic.source_question_id
        if source_id not in logic_data:
            logic_data[source_id] = []

        conditions = []
        if logic.condition_value:
            try:
                cond_list = json.loads(logic.condition_value)
                conditions = [c.get('value')
                              for c in cond_list if c.get('value')]
            except:
                conditions = [logic.condition_value]

        logic_data[source_id].append({
            'target': logic.target_question_id,
            'conditions': conditions,
            'condition_type': logic.condition_type,
            'action': logic.action
        })

    return JsonResponse({
        'success': True,
        'logic': logic_data,
        'questions_order': list(Questions.objects.filter(form=form_obj).order_by('order').values_list('id', flat=True))
    })


@login_required
def generate_qr_code(request, form_id):
    """Генерирует QR-код для ссылки на опрос"""
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)

    if not form_obj.is_published():
        return HttpResponse("Опрос не опубликован", status=400)

    survey_url = f"{request.scheme}://{request.get_host()}{reverse('answers:take_survey', kwargs={'unique_link': form_obj.link})}"

    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4,
    )
    qr.add_data(survey_url)
    qr.make(fit=True)

    img = qr.make_image(fill_color="#4361ee", back_color="white")
    buffer = BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)

    return HttpResponse(buffer, content_type='image/png')


@login_required
def create_form(request):
    templates = Templates.objects.all()

    if request.method == 'POST':
        form = FormsCreateForm(request.POST)

        if form.is_valid():
            form_obj = form.save(commit=False)
            form_obj.user = request.user
            form_obj.save()

            template = form_obj.template
            if template.has_questions():
                questions_count = copy_questions_from_template(
                    template, form_obj)
                messages.success(
                    request,
                    f'Опрос "{form_obj.title}" успешно создан! Скопировано {questions_count} вопросов из шаблона.'
                )
            else:
                messages.success(
                    request, f'Опрос "{form_obj.title}" успешно создан!'
                )

            return redirect('forms:edit_form', form_id=form_obj.id)
    else:
        form = FormsCreateForm()

    templates_info = []
    for template in templates:
        templates_info.append({
            'id': template.id,
            'name': template.name,
            'has_questions': template.has_questions(),
            'questions_count': template.get_questions_count(),
        })

    context = {
        'form': form,
        'available_templates': templates_info,
        'page_title': 'Создание нового опроса'
    }

    return render(request, 'forms/create_form.html', context)


def copy_questions_from_template(template, form):
    """Копирует вопросы из шаблона в форму"""
    template_questions = Questions.objects.filter(
        template=template).order_by('order')

    for template_q in template_questions:
        new_question = Questions.objects.create(
            type=template_q.type,
            order=template_q.order,
            template=None,
            form=form
        )

        settings = QuestionSettings.objects.filter(question=template_q)
        for setting in settings:
            QuestionSettings.objects.create(
                setting=setting.setting,
                question=new_question,
                value=setting.value
            )

    return template_questions.count()


@login_required
def edit_form(request, form_id):
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)

    if request.method == 'POST':
        title = request.POST.get('title')
        if title:
            form_obj.title = title
            form_obj.save()
            messages.success(request, 'Название опроса обновлено')
            return redirect('forms:edit_form', form_id=form_id)

    questions = Questions.objects.filter(form=form_obj).order_by('order')
    all_question_types = Types.objects.all().order_by('id')

    questions_data = []
    for q in questions:
        settings = q.get_all_settings()
        question_type = q.type.name_slug if q.type else 'text'
        question_text = settings.get('text', '')

        variants = []
        if 'variant_point' in settings:
            try:
                variants_data = json.loads(settings['variant_point'])
                variants = [v.get('text', '') for v in variants_data]
            except:
                variants = []

        columns = []
        rows = []
        if question_type == 'matrix':
            if 'column' in settings:
                try:
                    columns_data = json.loads(settings['column'])
                    columns = [c.get('text', '') for c in columns_data]
                except:
                    columns = []
            if 'row' in settings:
                try:
                    rows_data = json.loads(settings['row'])
                    rows = [r.get('text', '') for r in rows_data]
                except:
                    rows = []

        questions_data.append({
            'id': q.id,
            'type': question_type,
            'type_display': q.type.name if q.type else 'Текстовое поле',
            'text': question_text,
            'required': settings.get('is_required', 'true').lower() == 'true',
            'attachment': settings.get('attachment', 'false').lower() == 'true',
            'order': q.order,
            'settings': settings,
            'variants': variants,
            'columns': columns,
            'rows': rows,
            'view_type': settings.get('view_type', '1'),
            'min': settings.get('min', '0'),
            'max': settings.get('max', '100'),
            'left_label': settings.get('left_label', ''),
            'right_label': settings.get('right_label', ''),
            'integer_only': settings.get('integer_only', 'true').lower() == 'true',
        })

    context = {
        'form_obj': form_obj,
        'questions': questions_data,
        'all_question_types': all_question_types,
        'page_title': f'Редактирование: {form_obj.title}'
    }

    return render(request, 'forms/edit_form.html', context)


@login_required
@require_POST
@transaction.atomic
def save_question(request, form_id):
    """Сохраняет вопрос с настройками"""
    try:
        form_obj = get_object_or_404(Forms, id=form_id, user=request.user)
        question_id = request.POST.get('question_id')
        question_text = request.POST.get('text', '').strip()
        question_type_slug = request.POST.get('type', 'text')

        if question_type_slug == 'choice':
            variant_count = 0
            i = 0
            while True:
                data_key = f'choice_variant_data_{i}'
                if data_key in request.POST:
                    try:
                        variant = json.loads(request.POST[data_key])
                        if variant.get('text', '').strip():
                            variant_count += 1
                    except:
                        pass
                    i += 1
                else:
                    break

            if variant_count < 2:
                return JsonResponse({
                    'success': False,
                    'error': 'Добавьте минимум 2 варианта ответа'
                })

        if question_type_slug == 'matrix':
            column_count = 0
            i = 0
            while True:
                data_key = f'column_data_{i}'
                if data_key in request.POST:
                    try:
                        col = json.loads(request.POST[data_key])
                        if col.get('text', '').strip():
                            column_count += 1
                    except:
                        pass
                    i += 1
                else:
                    break

            row_count = 0
            i = 0
            while True:
                data_key = f'row_data_{i}'
                if data_key in request.POST:
                    try:
                        row = json.loads(request.POST[data_key])
                        if row.get('text', '').strip():
                            row_count += 1
                    except:
                        pass
                    i += 1
                else:
                    break

            if column_count < 1 or row_count < 1:
                return JsonResponse({
                    'success': False,
                    'error': 'Добавьте 1 столбец и 1 строку'
                })

        if question_type_slug == 'ranking':
            variant_count = 0
            i = 0
            while True:
                data_key = f'ranking_variant_data_{i}'
                if data_key in request.POST:
                    try:
                        variant = json.loads(request.POST[data_key])
                        if variant.get('text', '').strip():
                            variant_count += 1
                    except:
                        pass
                    i += 1
                else:
                    break

            if variant_count < 2:
                return JsonResponse({
                    'success': False,
                    'error': 'Добавьте минимум 2 варианта ответа'
                })

        if not question_text and question_type_slug != 'static':
            return JsonResponse({'success': False, 'error': 'Текст вопроса обязателен'})

        question_type_obj = get_object_or_404(
            Types, name_slug=question_type_slug)

        if question_id and question_id != 'new':
            question = Questions.objects.get(id=question_id, form=form_obj)
            question.type = question_type_obj
            question.save()
            QuestionSettings.objects.filter(question=question).delete()
        else:
            max_order = Questions.objects.filter(form=form_obj).aggregate(
                models.Max('order'))['order__max'] or 0
            question = Questions.objects.create(
                form=form_obj,
                type=question_type_obj,
                order=max_order + 1
            )

        save_question_settings(question, request.POST,
                               question_type_obj, request)

        return JsonResponse({
            'success': True,
            'question_id': question.id,
            'message': 'Вопрос сохранён'
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return JsonResponse({'success': False, 'error': str(e)})


def save_question_settings(question, post_data, question_type_obj, request=None):
    """Сохраняет настройки вопроса на основе доступных для типа"""
    available_settings = TypeSettings.objects.filter(
        type=question_type_obj
    ).select_related('setting')

    available_setting_names = {ts.setting.name for ts in available_settings}

    print(
        f'DEBUG: Available settings for {question_type_obj.name_slug}: {available_setting_names}')
    print(f'DEBUG: POST data keys: {list(post_data.keys())}')

    if 'text' in available_setting_names:
        value = post_data.get('text', '')
        if value or question.type.name_slug == 'static':
            save_setting(question, 'text', value)

    if 'is_required' in available_setting_names:
        value = 'true' if post_data.get('is_required') == 'on' else 'false'
        save_setting(question, 'is_required', value)

    if 'attachment' in available_setting_names:
        if request and hasattr(request, 'FILES'):
            uploaded_file = request.FILES.get('attachment_file')
            if uploaded_file:
                from django.utils import timezone
                import os
                import uuid

                upload_dir = f'question_attachments/form_{question.form_id}'
                file_ext = os.path.splitext(uploaded_file.name)[1]
                file_name = f'question_{question.id}_{uuid.uuid4().hex}{file_ext}'
                file_path = os.path.join(upload_dir, file_name)
                saved_path = default_storage.save(file_path, uploaded_file)

                file_info = {
                    'path': saved_path,
                    'original_name': uploaded_file.name,
                    'size': uploaded_file.size,
                    'mime_type': uploaded_file.content_type or '',
                    'uploaded_at': timezone.now().isoformat()
                }
                save_setting(question, 'attachment', json.dumps(
                    file_info, ensure_ascii=False))

        if post_data.get('remove_attachment') == '1':
            existing_attachment = question.get_setting_value('attachment')
            if existing_attachment:
                try:
                    file_info = json.loads(existing_attachment)
                    if file_info.get('path'):
                        default_storage.delete(file_info['path'])
                except:
                    pass
            QuestionSettings.objects.filter(
                question=question,
                setting__name='attachment'
            ).delete()

    if 'view_type' in available_setting_names:
        value = post_data.get('view_type', '1')
        save_setting(question, 'view_type', value)

    if 'variant_point' in available_setting_names and question_type_obj.name_slug == 'choice':
        variant_data = []
        i = 0
        while True:
            data_key = f'choice_variant_data_{i}'
            if data_key in post_data:
                try:
                    variant = json.loads(post_data[data_key])
                    variant_data.append(variant)
                except json.JSONDecodeError:
                    print(
                        f'DEBUG: Failed to parse JSON for {data_key}: {post_data[data_key]}')
                except Exception as e:
                    print(f'DEBUG: Error processing {data_key}: {e}')
                i += 1
            else:
                break

        if variant_data:
            save_setting(question, 'variant_point', json.dumps(
                variant_data, ensure_ascii=False))
            print(f"DEBUG: Saved {len(variant_data)} choice variants")
        else:
            QuestionSettings.objects.filter(
                question=question,
                setting__name='variant_point'
            ).delete()

    if 'variant_point' in available_setting_names and question_type_obj.name_slug == 'ranking':
        ranking_data = []
        i = 0
        while True:
            data_key = f'ranking_variant_data_{i}'
            if data_key in post_data:
                try:
                    variant = json.loads(post_data[data_key])
                    ranking_data.append(variant)
                except json.JSONDecodeError:
                    print(
                        f'DEBUG: Failed to parse JSON for {data_key}: {post_data[data_key]}')
                except Exception as e:
                    print(f'DEBUG: Error processing {data_key}: {e}')
                i += 1
            else:
                break

        if ranking_data:
            save_setting(question, 'variant_point', json.dumps(
                ranking_data, ensure_ascii=False))
            print(f'DEBUG: Saved {len(ranking_data)} ranking variants')

    if question_type_obj.name_slug in ['text', 'numeric', 'datetime']:
        correct_answers = []
        i = 0
        while True:
            data_key = f'correct_answer_data_{i}'
            if data_key in post_data:
                try:
                    answer = json.loads(post_data[data_key])
                    correct_answers.append(answer)
                except json.JSONDecodeError:
                    print(
                        f'DEBUG: Failed to parse JSON for {data_key}: {post_data[data_key]}')
                except Exception as e:
                    print(f'DEBUG: Error processing {data_key}: {e}')
                i += 1
            else:
                break

        if correct_answers:
            save_setting(question, 'correct_answers', json.dumps(
                correct_answers, ensure_ascii=False))
            print(f'DEBUG: Saved {len(correct_answers)} correct answers')

    if 'column' in available_setting_names:
        column_data = []
        i = 0
        while True:
            data_key = f'column_data_{i}'
            if data_key in post_data:
                try:
                    col = json.loads(post_data[data_key])
                    column_data.append(col)
                except json.JSONDecodeError:
                    print(
                        f'DEBUG: Failed to parse JSON for {data_key}: {post_data[data_key]}')
                except Exception as e:
                    print(f'DEBUG: Error processing {data_key}: {e}')
                i += 1
            else:
                break

        if not column_data:
            column_texts = post_data.getlist('column_text[]')
            for idx, text in enumerate(column_texts):
                if text.strip():
                    column_data.append({
                        'text': text.strip(),
                        'order': idx + 1
                    })

        if column_data:
            save_setting(question, 'column', json.dumps(
                column_data, ensure_ascii=False))
            print(f"DEBUG: Saved {len(column_data)} columns")
        else:
            QuestionSettings.objects.filter(
                question=question,
                setting__name='column'
            ).delete()

    if 'row' in available_setting_names:
        row_data = []
        i = 0
        while True:
            data_key = f'row_data_{i}'
            if data_key in post_data:
                try:
                    row = json.loads(post_data[data_key])
                    row_data.append(row)
                except json.JSONDecodeError:
                    print(
                        f'DEBUG: Failed to parse JSON for {data_key}: {post_data[data_key]}')
                except Exception as e:
                    print(f'DEBUG: Error processing {data_key}: {e}')
                i += 1
            else:
                break

        if not row_data:
            row_texts = post_data.getlist('row_text[]')
            for idx, text in enumerate(row_texts):
                if text.strip():
                    row_data.append({
                        'text': text.strip(),
                        'order': idx + 1
                    })

        if row_data:
            save_setting(question, 'row', json.dumps(
                row_data, ensure_ascii=False))
            print(f"DEBUG: Saved {len(row_data)} rows")
        else:
            QuestionSettings.objects.filter(
                question=question,
                setting__name='row'
            ).delete()

    if 'min' in available_setting_names:
        value = post_data.get('min', '')
        save_setting(question, 'min', value)

    if 'max' in available_setting_names:
        value = post_data.get('max', '')
        save_setting(question, 'max', value)

    if 'left_label' in available_setting_names:
        value = post_data.get('left_label', '')
        save_setting(question, 'left_label', value)
        print(f"DEBUG: Saved left_label = '{value}'")

    if 'right_label' in available_setting_names:
        value = post_data.get('right_label', '')
        save_setting(question, 'right_label', value)
        print(f"DEBUG: Saved right_label = '{value}'")

    if 'integer_only' in available_setting_names:
        value = 'true' if post_data.get('integer_only') == 'on' else 'false'
        save_setting(question, 'integer_only', value)

    print(f'DEBUG: Finished saving settings for question {question.id}')


def save_setting(question, setting_name, value):
    """Сохраняет конкретную настройку для вопроса"""
    try:
        setting_obj = Settings.objects.get(name=setting_name)
        QuestionSettings.objects.create(
            question=question,
            setting=setting_obj,
            value=str(value)
        )
        print(
            f"DEBUG save_setting: Saved '{setting_name}' for question {question.id}")
    except Settings.DoesNotExist:
        setting_obj = Settings.objects.create(
            name=setting_name,
            default_value=''
        )
        QuestionSettings.objects.create(
            question=question,
            setting=setting_obj,
            value=str(value)
        )
        print(
            f"DEBUG save_setting: Created and saved '{setting_name}' for question {question.id}")


@login_required
def get_question_form(request, form_id):
    """Возвращает HTML форму для создания/редактирования вопроса"""
    try:
        form_obj = get_object_or_404(Forms, id=form_id, user=request.user)
        question_id = request.GET.get('question_id', 'new')
        question_data = None
        question_json = 'null'

        if question_id != 'new':
            try:
                question = Questions.objects.get(
                    id=int(question_id),
                    form=form_obj
                )

                settings = question.get_all_settings()

                variants = []
                if 'variant_point' in settings:
                    try:
                        variants = json.loads(settings['variant_point'])
                        print(
                            f'DEBUG: Loaded variants for question {question_id}: {variants}')
                    except (json.JSONDecodeError, TypeError) as e:
                        print(f'DEBUG: Failed to parse variants: {e}')
                        variants = []

                correct_answers = []
                if 'correct_answers' in settings:
                    try:
                        correct_answers = json.loads(
                            settings['correct_answers'])
                        print(
                            f"DEBUG: Loaded correct answers for question {question_id}: {correct_answers}")
                        question_type = question.type.name_slug if question.type else 'text'
                        view_type = settings.get('view_type', '1')

                        if question_type == 'datetime' and view_type == '1':
                            for answer in correct_answers:
                                if 'text' in answer and answer['text']:
                                    date_str = answer['text']
                                    import re
                                    date_match = re.match(
                                        r'^(\d{2})\.(\d{2})\.(\d{4})$', date_str)
                                    if date_match:
                                        answer['text'] = f"{date_match.group(3)}-{date_match.group(2)}-{date_match.group(1)}"
                                        print(
                                            f"DEBUG: Converted date for display: {date_str} -> {answer['text']}")
                                    else:
                                        iso_match = re.match(
                                            r'^(\d{4})-(\d{2})-(\d{2})$', date_str)
                                        if not iso_match:
                                            try:
                                                from datetime import datetime
                                                parsed = datetime.strptime(
                                                    date_str, '%d.%m.%Y')
                                                answer['text'] = parsed.strftime(
                                                    '%Y-%m-%d')
                                                print(
                                                    f"DEBUG: Parsed date: {date_str} -> {answer['text']}")
                                            except ValueError:
                                                pass

                    except (json.JSONDecodeError, TypeError) as e:
                        print(f"DEBUG: Failed to parse correct answers: {e}")
                        correct_answers = []

                columns = []
                rows = []
                if 'column' in settings:
                    try:
                        columns = json.loads(settings['column'])
                    except (json.JSONDecodeError, TypeError):
                        columns = []
                if 'row' in settings:
                    try:
                        rows = json.loads(settings['row'])
                    except (json.JSONDecodeError, TypeError):
                        rows = []

                question_data = {
                    'id': question.id,
                    'type': question.type.name_slug if question.type else 'text',
                    'text': settings.get('text', ''),
                    'required': settings.get('is_required', 'true').lower() == 'true',
                    'attachment': settings.get('attachment', 'false'),
                    'attachment_display': None,
                    'variants': variants,
                    'correct_answers': correct_answers,
                    'columns': columns,
                    'rows': rows,
                    'view_type': settings.get('view_type', '1'),
                    'min': settings.get('min', ''),
                    'max': settings.get('max', ''),
                    'left_label': settings.get('left_label', ''),
                    'right_label': settings.get('right_label', ''),
                    'integer_only': settings.get('integer_only', 'true'),
                }

                if 'integer_only' in settings:
                    question_data['integer_only'] = settings.get('integer_only', 'true')
                else:
                    question_data['integer_only'] = 'true'

                attachment_raw = settings.get('attachment', 'false')
                if attachment_raw != 'false' and attachment_raw:
                    try:
                        attachment_data = json.loads(attachment_raw)
                        question_data['attachment_display'] = attachment_data.get(
                            'original_name', 'Файл')
                    except:
                        question_data['attachment_display'] = attachment_raw

                question_json = json.dumps(question_data, ensure_ascii=False)
                print(
                    f"DEBUG: Question JSON prepared: {question_json[:200]}...")

            except (Questions.DoesNotExist, ValueError) as e:
                print(f"DEBUG: Error loading question: {e}")
                pass

        question_types = Types.objects.all().order_by('id')
        question_types_with_settings = []

        for qt in question_types:
            type_settings = TypeSettings.objects.filter(
                type=qt
            ).select_related('setting')

            setting_names = [s.setting.name for s in type_settings]

            question_types_with_settings.append({
                'id': qt.id,
                'slug': qt.name_slug,
                'name': qt.name,
                'settings': setting_names
            })

        context = {
            'question': question_data,
            'form_id': form_id,
            'question_types': question_types_with_settings,
            'question_json': question_json,
        }

        return render(request, 'forms/partials/question_form.html', context)

    except Exception as e:
        import traceback
        traceback.print_exc()
        return HttpResponse(f"Ошибка: {str(e)}", status=500)


@login_required
@require_POST
def delete_question(request, form_id, question_id):
    try:
        form_obj = get_object_or_404(Forms, id=form_id, user=request.user)
        question = Questions.objects.get(id=question_id, form=form_obj)
        question.delete()
        questions = Questions.objects.filter(form=form_obj).order_by('order')
        for index, q in enumerate(questions, 1):
            q.order = index
            q.save()

        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@login_required
@require_POST
def update_questions_order(request, form_id):
    try:
        form_obj = get_object_or_404(Forms, id=form_id, user=request.user)
        order_data = json.loads(request.body).get('order', [])

        for item in order_data:
            question = Questions.objects.get(
                id=item.get('id'),
                form=form_obj
            )
            question.order = item.get('order')
            question.save()

        return JsonResponse({'success': True})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@login_required
@require_POST
def publish_form(request, form_id):
    form_obj = get_object_or_404(Forms, pk=form_id, user=request.user)
    action = request.POST.get("action")

    if action == "publish" or (action is None and not form_obj.link):
        if not form_obj.link:
            form_obj.link = uuid.uuid4()
        message = "Опрос опубликован"
        toast_type = "success"
    elif action == "unpublish" or (action is None and form_obj.link):
        form_obj.link = None
        message = "Опрос снят с публикации"
        toast_type = "warning"
    else:
        return JsonResponse({
            "success": False,
            "error": "Неверное действие"
        }, status=400)

    form_obj.save(update_fields=["link"])

    return JsonResponse({
        "success": True,
        "message": message,
        "toast_type": toast_type,
        "is_published": bool(form_obj.link),
        "link": str(form_obj.link) if form_obj.link else "",
    })


@login_required
def my_forms(request):
    forms_list = Forms.objects.filter(user=request.user)

    search_query = request.GET.get('search', '').strip()
    if search_query:
        forms_list = forms_list.filter(title__icontains=search_query)

    status_filter = request.GET.get('status', 'all')
    if status_filter == 'published':
        forms_list = forms_list.filter(link__isnull=False)
    elif status_filter == 'draft':
        forms_list = forms_list.filter(link__isnull=True)
    elif status_filter == 'active':
        from django.utils import timezone
        forms_list = forms_list.filter(
            models.Q(date_end__isnull=True) | models.Q(
                date_end__gte=timezone.now())
        )
    elif status_filter == 'expired':
        from django.utils import timezone
        forms_list = forms_list.filter(date_end__lt=timezone.now())

    sort_by = request.GET.get('sort', 'date_created_desc')
    if sort_by == 'title_asc':
        forms_list = forms_list.order_by('title')
    elif sort_by == 'title_desc':
        forms_list = forms_list.order_by('-title')
    elif sort_by == 'date_created_asc':
        forms_list = forms_list.order_by('date_created')
    elif sort_by == 'date_created_desc':
        forms_list = forms_list.order_by('-date_created')

    paginator = Paginator(forms_list, 9)
    page_number = request.GET.get('page')
    forms = paginator.get_page(page_number)

    context = {
        'forms': forms,
        'page_title': 'Мои опросы',
        'search_query': search_query,
        'status_filter': status_filter,
        'sort_by': sort_by,
    }
    return render(request, 'forms/list_forms.html', context)


@login_required
@require_POST
def delete_form(request, form_id):
    try:
        form_obj = get_object_or_404(Forms, id=form_id, user=request.user)
        title = form_obj.title
        form_obj.delete()
        messages.success(request, f'Опрос "{title}" успешно удалён')
        return redirect('forms:my_forms')
    except Exception as e:
        messages.error(request, f'Ошибка при удалении опроса: {str(e)}')
        return redirect('forms:my_forms')


@login_required
@require_POST
def update_form_dates(request, form_id):
    """Обновляет дату окончания опроса"""
    try:
        form_obj = get_object_or_404(Forms, id=form_id, user=request.user)

        date_end_str = request.POST.get('date_end', '')
        is_infinite = request.POST.get('is_infinite', 'false') == 'true'

        if is_infinite:
            form_obj.date_end = None
            message = "Опрос стал бессрочным"
        elif date_end_str:
            from django.utils import timezone
            import datetime

            date_end = datetime.datetime.fromisoformat(date_end_str)

            if timezone.is_naive(date_end):
                date_end = timezone.make_aware(date_end)

            if date_end <= timezone.now():
                return JsonResponse({
                    'success': False,
                    'error': 'Дата окончания должна быть в будущем'
                }, status=400)

            form_obj.date_end = date_end
            message = f"Дата окончания установлена на {date_end.strftime('%d.%m.%Y %H:%M')}"
        else:
            return JsonResponse({
                'success': False,
                'error': 'Не указана дата окончания'
            }, status=400)

        form_obj.save(update_fields=['date_end'])

        return JsonResponse({
            'success': True,
            'message': message,
            'date_end': form_obj.date_end.isoformat() if form_obj.date_end else None,
            'is_infinite': form_obj.date_end is None
        })

    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)
