from django.urls import path
from . import views


app_name = 'forms'

urlpatterns = [
    path('create/', views.create_form, name='create_form'),
    path('my-forms/', views.my_forms, name='my_forms'),
    path('edit/<int:form_id>/', views.edit_form, name='edit_form'),
    path('edit/<int:form_id>/save-question/',
         views.save_question, name='save_question'),
    path('edit/<int:form_id>/delete-question/<int:question_id>/',
         views.delete_question, name='delete_question'),
    path('edit/<int:form_id>/update-order/',
         views.update_questions_order, name='update_questions_order'),
    path('edit/<int:form_id>/publish/',
         views.publish_form, name='publish_form'),
    path('edit/<int:form_id>/get-question-form/',
         views.get_question_form, name='get_question_form'),
    path('delete/<int:form_id>/', views.delete_form, name='delete_form'),
    path('qr/<int:form_id>/', views.generate_qr_code, name='generate_qr_code'),
    path('edit/<int:form_id>/update-dates/',
         views.update_form_dates, name='update_form_dates'),
    path('edit/<int:form_id>/logic/',
         views.edit_question_logic, name='edit_question_logic'),
    path('edit/<int:form_id>/logic/save/',
         views.save_question_logic, name='save_question_logic'),
    path('edit/<int:form_id>/logic/delete/<int:logic_id>/',
         views.delete_question_logic, name='delete_question_logic'),
    path('edit/<int:form_id>/logic/preview/',
         views.preview_question_logic, name='preview_question_logic'),
    path('edit/<int:form_id>/logic/settings/',
         views.save_logic_settings, name='save_logic_settings'),
    path('edit/<int:form_id>/update-max-attempts/',
         views.update_max_attempts,
         name='update_max_attempts'),
    path('edit/<int:form_id>/update-anonymous-settings/',
         views.update_anonymous_settings,
         name='update_anonymous_settings'),
]
