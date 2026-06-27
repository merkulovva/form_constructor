import json
import csv
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponse
from django.contrib import messages
from django.views.decorators.http import require_GET
from django.core.paginator import Paginator
from django.utils import timezone
from django.contrib.auth import get_user_model
from forms.models import Forms
from answers.models import Attempts, Answers
from .utils import (
    calculate_basic_metrics,
    calculate_descriptive_metrics,
    calculate_diagnostic_metrics,
    calculate_sentiment_metrics,
    calculate_full_analytics,
    extract_answer_value,
    calculate_custom_cross_tab,
)


def get_sort_key(title):
    if not title:
        return ('', '')

    title_lower = title.lower()

    first_char = title_lower[0] if title_lower else ''
    first_ord = ord(first_char) if first_char else 0

    if 1040 <= first_ord <= 1071:
        normalized = first_ord + 32
    elif 1072 <= first_ord <= 1103:
        normalized = first_ord
    else:
        normalized = first_ord + 1000

    return (normalized, title_lower)


@login_required
def my_analytics(request):
    from django.db.models import Count, Q

    forms_qs = Forms.objects.filter(user=request.user)

    search_query = request.GET.get('search', '').strip()
    if search_query:
        forms_qs = forms_qs.filter(title__icontains=search_query)

    status_filter = request.GET.get('status', 'all')
    if status_filter == 'published':
        forms_qs = forms_qs.filter(link__isnull=False)
    elif status_filter == 'draft':
        forms_qs = forms_qs.filter(link__isnull=True)
    elif status_filter == 'active':
        forms_qs = forms_qs.filter(
            Q(date_end__isnull=True) | Q(date_end__gte=timezone.now())
        )
    elif status_filter == 'expired':
        forms_qs = forms_qs.filter(date_end__lt=timezone.now())

    answers_filter = request.GET.get('answers', 'all')
    if answers_filter == 'has_answers':
        form_ids_with_answers = Attempts.objects.filter(
            form__user=request.user,
            is_complete=True
        ).values_list('form_id', flat=True).distinct()
        forms_qs = forms_qs.filter(id__in=form_ids_with_answers)
    elif answers_filter == 'no_answers':
        form_ids_with_answers = Attempts.objects.filter(
            form__user=request.user,
            is_complete=True
        ).values_list('form_id', flat=True).distinct()
        forms_qs = forms_qs.exclude(id__in=form_ids_with_answers)

    sort_by = request.GET.get('sort', 'date_created_desc')

    if sort_by == 'title_asc':
        forms_list = list(forms_qs)
        forms_list.sort(key=lambda x: get_sort_key(x.title))
    elif sort_by == 'title_desc':
        forms_list = list(forms_qs)
        forms_list.sort(key=lambda x: get_sort_key(x.title), reverse=True)
    elif sort_by == 'date_created_asc':
        forms_list = forms_qs.order_by('date_created')
    elif sort_by == 'date_created_desc':
        forms_list = forms_qs.order_by('-date_created')
    elif sort_by == 'answers_desc':
        forms_list = forms_qs.annotate(
            answers_count=Count('attempts', filter=Q(
                attempts__is_complete=True))
        ).order_by('-answers_count')
    elif sort_by == 'answers_asc':
        forms_list = forms_qs.annotate(
            answers_count=Count('attempts', filter=Q(
                attempts__is_complete=True))
        ).order_by('answers_count')
    else:
        forms_list = forms_qs.order_by('-date_created')

    forms_with_stats = []
    for form in forms_list:
        attempts_count = Attempts.objects.filter(
            form=form, is_complete=True).count()
        forms_with_stats.append({
            'form': form,
            'attempts_count': attempts_count,
            'has_analytics': attempts_count > 0,
        })

    paginator = Paginator(forms_with_stats, 9)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'page_title': 'Отчёты и аналитика',
        'search_query': search_query,
        'status_filter': status_filter,
        'answers_filter': answers_filter,
        'sort_by': sort_by,
    }

    return render(request, 'analytics/my_analytics.html', context)


@login_required
def form_analytics(request, form_id):
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)

    attempts_count = Attempts.objects.filter(
        form=form_obj, is_complete=True).count()

    if attempts_count == 0:
        messages.warning(
            request, 'У этого опроса пока нет ответов для анализа.')
        return redirect('analytics:my_analytics')

    analytics = calculate_full_analytics(form_obj)

    context = {
        'form_obj': form_obj,
        'analytics': analytics,
        'analytics_json': json.dumps(analytics, default=str),
        'page_title': f'Аналитика: {form_obj.title}',
        'attempts_count': attempts_count,
    }

    return render(request, 'analytics/form_analytics.html', context)


@login_required
@require_GET
def basic_metrics_api(request, form_id):
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)
    metrics = calculate_basic_metrics(form_obj)
    return JsonResponse({'success': True, 'data': metrics})


@login_required
@require_GET
def descriptive_metrics_api(request, form_id):
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)
    metrics = calculate_descriptive_metrics(form_obj)
    return JsonResponse({
        'success': True,
        'data': metrics,
    })


@login_required
@require_GET
def diagnostic_metrics_api(request, form_id):
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)
    metrics = calculate_diagnostic_metrics(form_obj)
    return JsonResponse({
        'success': True,
        'data': metrics,
    })


@login_required
@require_GET
def correlation_api(request, form_id):
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)

    question_id_1 = request.GET.get('question_1')
    question_id_2 = request.GET.get('question_2')

    if not question_id_1 or not question_id_2:
        return JsonResponse({
            'success': False,
            'error': 'Необходимо выбрать два вопроса'
        })

    try:
        question_id_1 = int(question_id_1)
        question_id_2 = int(question_id_2)
    except ValueError:
        return JsonResponse({
            'success': False,
            'error': 'Некорректные ID вопросов'
        })

    from .utils import calculate_correlations_for_selected
    result = calculate_correlations_for_selected(
        form_obj, question_id_1, question_id_2)

    if result is None:
        return JsonResponse({
            'success': False,
            'error': 'Недостаточно данных для расчёта корреляции (минимум 3 пары ответов)'
        })

    return JsonResponse({
        'success': True,
        'data': result
    })


@login_required
@require_GET
def sentiment_metrics_api(request, form_id):
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)
    metrics = calculate_sentiment_metrics(form_obj)
    return JsonResponse({
        'success': True,
        'data': metrics,
    })


@login_required
@require_GET
def question_analytics_api(request, form_id, question_id):
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)

    from forms.models import Questions
    question = get_object_or_404(Questions, id=question_id, form=form_obj)

    from .utils import analyze_question
    data = analyze_question(question, form_obj)

    return JsonResponse({
        'success': True,
        'data': data,
    })


@login_required
def export_analytics(request, form_id):
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)

    analytics = calculate_full_analytics(form_obj)

    response = HttpResponse(
        json.dumps(analytics, ensure_ascii=False, indent=2, default=str),
        content_type='application/json'
    )
    response['Content-Disposition'] = f'attachment; filename="analytics_form_{form_id}.json"'

    return response


@login_required
def export_analytics_csv(request, form_id):
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)

    from forms.models import Questions
    questions = Questions.objects.filter(form=form_obj).order_by('order')

    attempts = Attempts.objects.filter(
        form=form_obj, is_complete=True).order_by('date_created')

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="responses_form_{form_id}.csv"'

    writer = csv.writer(response)

    headers = ['№ п/п', 'Дата', 'Пользователь']
    for q in questions:
        text = q.get_text()[:50] if q.get_text() else f'Вопрос {q.order}'
        headers.append(text)
    writer.writerow(headers)

    for idx, attempt in enumerate(attempts, start=1):
        row = [
            idx,
            attempt.date_created.strftime('%d.%m.%Y %H:%M'),
            attempt.user.username if attempt.user else 'Аноним',
        ]

        answers_map = {}
        for answer in attempt.answers_set.all():
            answers_map[answer.question_id] = extract_answer_value(answer)

        for q in questions:
            answer_value = answers_map.get(q.id, '')
            if isinstance(answer_value, list):
                answer_value = ', '.join(str(v) for v in answer_value)
            elif answer_value is None:
                answer_value = ''
            else:
                answer_value = str(answer_value)
            answer_value = answer_value.replace(
                '\n', ' ').replace('\r', '')[:200]
            row.append(answer_value)

        writer.writerow(row)

    return response


@login_required
def chart_data_api(request, form_id):
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)

    from forms.models import Questions
    questions = Questions.objects.filter(form=form_obj).order_by('order')

    charts = []

    for question in questions:
        question_type = question.type.name_slug if question.type else 'text'
        settings = question.get_all_settings()

        if question_type == 'static':
            continue

        attempts = Attempts.objects.filter(form=form_obj, is_complete=True)
        answers = Answers.objects.filter(
            question=question, attempt__in=attempts)

        chart_data = None

        if question_type == 'choice':
            from .utils import analyze_choice_question
            analysis = analyze_choice_question(answers, settings)

            if analysis.get('distribution'):
                chart_data = {
                    'type': 'pie',
                    'question_id': question.id,
                    'question_text': question.get_text(),
                    'labels': [d['text'] for d in analysis['distribution']],
                    'datasets': [{
                        'data': [d['count'] for d in analysis['distribution']],
                        'backgroundColor': [
                            '#0d6efd', '#198754', '#ffc107', '#dc3545',
                            '#0dcaf0', '#d63384', '#6c757d', '#fd7e14',
                            '#20c997', '#6610f2',
                        ],
                    }],
                }

        elif question_type == 'numeric':
            from .utils import analyze_numeric_question
            analysis = analyze_numeric_question(answers, settings)

            if analysis.get('histogram'):
                chart_data = {
                    'type': 'bar',
                    'question_id': question.id,
                    'question_text': question.get_text(),
                    'labels': [h['range'] for h in analysis['histogram']],
                    'datasets': [{
                        'label': 'Количество ответов',
                        'data': [h['count'] for h in analysis['histogram']],
                        'backgroundColor': '#0d6efd',
                    }],
                }

        elif question_type == 'ranking':
            from .utils import analyze_ranking_question
            analysis = analyze_ranking_question(answers, settings)

            if analysis.get('avg_positions'):
                sorted_items = sorted(
                    analysis['avg_positions'].items(), key=lambda x: x[1])
                chart_data = {
                    'type': 'bar',
                    'question_id': question.id,
                    'question_text': question.get_text(),
                    'labels': [item[0] for item in sorted_items],
                    'datasets': [{
                        'label': 'Средняя позиция',
                        'data': [item[1] for item in sorted_items],
                        'backgroundColor': '#198754',
                    }],
                }

        if chart_data:
            charts.append(chart_data)

    return JsonResponse({
        'success': True,
        'charts': charts,
    })


@login_required
def sentiment_chart_api(request, form_id):
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)

    metrics = calculate_sentiment_metrics(form_obj)

    if not metrics.get('sentiment_distribution'):
        return JsonResponse({
            'success': False,
            'error': 'Нет текстовых ответов для анализа',
        })

    dist = metrics['sentiment_distribution']

    chart_data = {
        'type': 'doughnut',
        'labels': ['Позитивные', 'Нейтральные', 'Негативные'],
        'datasets': [{
            'data': [
                dist['positive']['count'],
                dist['neutral']['count'],
                dist['negative']['count'],
            ],
            'backgroundColor': ['#198754', '#6c757d', '#dc3545'],
        }],
        'keywords': metrics.get('keywords', []),
        'avg_sentiment': metrics.get('avg_sentiment', 0),
        'sentiment_label': metrics.get('sentiment_label', ''),
    }

    return JsonResponse({
        'success': True,
        'chart': chart_data,
    })


@login_required
@require_GET
def respondent_attempt_api(request, form_id, attempt_id):
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)

    from .utils import get_respondent_attempt_data
    data = get_respondent_attempt_data(form_obj, attempt_id)

    if not data:
        return JsonResponse({
            'success': False,
            'error': 'Попытка не найдена'
        })

    return JsonResponse({
        'success': True,
        'data': data,
    })


@login_required
@require_GET
def respondents_list_api(request, form_id):
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)

    from .utils import get_form_respondents
    respondents = get_form_respondents(form_obj)

    seen_ids = set()
    unique_respondents = []
    for r in respondents:
        if r['id'] not in seen_ids:
            seen_ids.add(r['id'])
            if r.get('is_anonymous'):
                r['display_name'] = r['username']
            else:
                r['display_name'] = r['username']
            unique_respondents.append(r)

    return JsonResponse({
        'success': True,
        'data': unique_respondents,
    })


@login_required
@require_GET
def respondent_attempts_api(request, form_id, respondent_id):
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)

    from .utils import get_respondent_attempts
    data = get_respondent_attempts(form_obj, respondent_id)

    if not data:
        return JsonResponse({
            'success': False,
            'error': 'Респондент не найден'
        })

    return JsonResponse({
        'success': True,
        'data': data,
    })


@login_required
@require_GET
def respondent_analytics_api(request, form_id, respondent_id):
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)

    from .utils import calculate_respondent_analytics

    User = get_user_model()

    respondent = None
    is_anonymous = False

    try:
        respondent = User.objects.get(id=int(respondent_id))
    except (User.DoesNotExist, ValueError):
        is_anonymous = True

        if respondent_id.startswith('anon_'):
            try:
                attempt_id = int(respondent_id.split('_')[1])
                from answers.models import Attempts
                attempt = Attempts.objects.get(
                    id=attempt_id, form=form_obj, is_complete=True, user__isnull=True)
                respondent = None
            except (Attempts.DoesNotExist, IndexError, ValueError):
                return JsonResponse({
                    'success': False,
                    'error': 'Респондент не найден'
                })

    analytics = calculate_respondent_analytics(
        form_obj, respondent.id if respondent else None)

    if not analytics:
        return JsonResponse({
            'success': False,
            'error': 'Нет данных для этого респондента'
        })

    return JsonResponse({
        'success': True,
        'data': analytics,
        'is_anonymous': is_anonymous,
    })


@login_required
@require_GET
def descriptive_for_respondent_api(request, form_id, respondent_id):
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)

    from .utils import get_respondent_descriptive_data
    data = get_respondent_descriptive_data(form_obj, respondent_id)

    if not data:
        return JsonResponse({
            'success': False,
            'error': 'Респондент не найден'
        })

    return JsonResponse({
        'success': True,
        'data': data,
    })


@login_required
@require_GET
def filtered_analytics_api(request, form_id):
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)

    respondent_id = request.GET.get('respondent_id')
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')

    if respondent_id and respondent_id != 'all':
        try:
            respondent_id = int(
                respondent_id) if respondent_id.isdigit() else None
        except (ValueError, AttributeError):
            respondent_id = None

    from .utils import calculate_basic_metrics, calculate_descriptive_metrics

    basic = calculate_basic_metrics(
        form_obj, date_from, date_to, respondent_id)
    descriptive = calculate_descriptive_metrics(form_obj, respondent_id)

    return JsonResponse({
        'success': True,
        'data': {
            'basic_metrics': basic,
            'descriptive_metrics': descriptive,
        }
    })


@login_required
@require_GET
def custom_cross_tab_api(request, form_id):
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)

    question_ids = request.GET.getlist('question_ids[]')
    if not question_ids:
        question_ids = request.GET.getlist('question_ids')

    if len(question_ids) < 2:
        return JsonResponse({
            'success': False,
            'error': 'Выберите минимум 2 вопроса для кросс-табуляции'
        })

    from forms.models import Questions

    questions = []
    for qid in question_ids:
        try:
            q = Questions.objects.get(id=int(qid), form=form_obj)
            questions.append(q)
        except (Questions.DoesNotExist, ValueError):
            pass

    if len(questions) < 2:
        return JsonResponse({
            'success': False,
            'error': 'Вопросы не найдены'
        })

    cross_tab_data = calculate_custom_cross_tab(form_obj, questions)

    return JsonResponse({
        'success': True,
        'data': cross_tab_data
    })


@login_required
@require_GET
def check_new_answers_api(request, form_id):
    form_obj = get_object_or_404(Forms, id=form_id, user=request.user)

    last_check = request.GET.get('last_check')
    last_total = request.GET.get('last_total')

    current_total = Attempts.objects.filter(
        form=form_obj, is_complete=True).count()
    current_completed = Attempts.objects.filter(
        form=form_obj, is_complete=True).count()

    result = {
        'total': current_total,
        'completed': current_completed,
        'new_total': 0,
        'new_completed': 0
    }

    if last_total is not None:
        try:
            last_total_int = int(last_total)
            result['new_total'] = max(0, current_total - last_total_int)
        except ValueError:
            pass

    return JsonResponse({'success': True, 'data': result})
