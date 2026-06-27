from django.urls import path
from . import views

app_name = 'answers'

urlpatterns = [
    path('survey/<uuid:unique_link>/', views.take_survey, name='take_survey'),
    path('survey/<uuid:unique_link>/thank-you/', views.survey_thank_you, name='survey_thank_you'),
    path('survey/<uuid:unique_link>/expired/', views.survey_expired, name='survey_expired'),
    path('preview/<int:form_id>/', views.survey_preview, name='survey_preview'),
    path('my-responses/', views.my_responses, name='my_responses'),
    path('response/<int:attempt_id>/', views.response_detail, name='response_detail'),
    path('response/<int:attempt_id>/export/<str:format>/', views.export_response, name='export_response'),
    path('api/survey/<uuid:unique_link>/save/', views.save_answer_ajax, name='save_answer_ajax'),
    path('api/survey/<uuid:unique_link>/upload/', views.upload_file_ajax, name='upload_file_ajax'),
    path('api/survey/<uuid:unique_link>/clear/', views.clear_answer_ajax, name='clear_answer_ajax'),
    path('api/survey/<uuid:unique_link>/save-all/', views.save_all_answers_ajax, name='save_all_answers_ajax'),
    path('api/survey/<uuid:unique_link>/status/', views.get_attempt_status, name='get_attempt_status'),
    path('download/question/<int:question_id>/', views.download_question_attachment, name='download_question_attachment'),
    path('download/answer/<int:answer_id>/', views.download_answer_file, name='download_answer_file'),
    path('download/answer/<int:answer_id>/<int:file_index>/', views.download_answer_file, name='download_answer_file_index'),
    path('attachment/<int:question_id>/serve/', views.serve_attachment, name='serve_attachment'),
]