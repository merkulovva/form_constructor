from django.db import models
from django.conf import settings
from forms.models import Forms, Questions


class Attempts(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL,
                             on_delete=models.SET_NULL, null=True, blank=True)
    form = models.ForeignKey(Forms, on_delete=models.CASCADE)
    date_created = models.DateTimeField(auto_now_add=True)
    is_complete = models.BooleanField(default=False)

    @classmethod
    def get_user_attempts_count(cls, form_obj, user):
        """Возвращает количество завершенных попыток пользователя для данного опроса"""
        if not user or not user.is_authenticated:
            return 0
        return cls.objects.filter(
            form=form_obj,
            user=user,
            is_complete=True
        ).count()

    @classmethod
    def can_user_attempt(cls, form_obj, user):
        """Проверяет, может ли пользователь начать новую попытку"""
        if form_obj.max_attempts == 0:
            return True, None

        attempts_count = cls.get_user_attempts_count(form_obj, user)
        if attempts_count >= form_obj.max_attempts:
            return False, f'Вы исчерпали лимит попыток ({form_obj.max_attempts} из {form_obj.max_attempts})'

        remaining = form_obj.max_attempts - attempts_count
        return True, f'Осталось попыток: {remaining}'

    class Meta:
        db_table = 'attempts'
        ordering = ['-date_created']
        indexes = [
            models.Index(fields=['form', 'date_created']),
        ]


class Answers(models.Model):
    question = models.ForeignKey(Questions, on_delete=models.CASCADE)
    attempt = models.ForeignKey(Attempts, on_delete=models.CASCADE)
    value = models.TextField(blank=True, null=True)
    date_create = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'answers'
        ordering = ['question__order', 'date_create']
        unique_together = ['attempt', 'question']
        indexes = [
            models.Index(fields=['attempt', 'question']),
        ]

    def get_value(self):
        """Возвращает значение ответа"""
        return self.value
