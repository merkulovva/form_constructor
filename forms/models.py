from django.db import models
from django.conf import settings
from django.utils import timezone


class Templates(models.Model):
    name = models.CharField(max_length=100)

    def has_questions(self):
        """Проверяет, есть ли вопросы в шаблоне"""
        return Questions.objects.filter(template=self).exists()

    def get_questions_count(self):
        """Возвращает количество вопросов в шаблоне"""
        return Questions.objects.filter(template=self).count()

    class Meta:
        db_table = 'templates'


class Types(models.Model):
    name = models.CharField(max_length=100)
    name_slug = models.CharField(max_length=50, unique=True)

    class Meta:
        db_table = 'types'


class Settings(models.Model):
    name = models.CharField(max_length=100)
    default_value = models.TextField(blank=True, null=True)

    class Meta:
        db_table = 'settings'


class TypeSettings(models.Model):
    setting = models.ForeignKey(Settings, on_delete=models.CASCADE)
    type = models.ForeignKey(Types, on_delete=models.CASCADE)

    class Meta:
        db_table = 'type_settings'
        unique_together = ('setting', 'type')


class Forms(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL,
                             on_delete=models.CASCADE)
    template = models.ForeignKey(Templates, on_delete=models.PROTECT)
    date_created = models.DateTimeField(auto_now_add=True)
    date_end = models.DateTimeField(blank=True, null=True)
    date_updated = models.DateTimeField(auto_now=True)
    title = models.CharField(max_length=150)
    link = models.UUIDField(editable=True, null=True, unique=True)
    logic_settings = models.JSONField(default=dict, blank=True)

    max_attempts = models.PositiveIntegerField(
        default=0,
        help_text='Максимальное количество попыток прохождения. 0 - без ограничений'
    )
    allow_anonymous = models.BooleanField(
        default=True,
        help_text='Разрешить прохождение опроса без авторизации'
    )

    class Meta:
        db_table = 'forms'
        ordering = ['-date_created']

    def is_active(self):
        if not self.date_end:
            return True
        return self.date_end > timezone.now()

    def is_published(self):
        return bool(self.link)


class Questions(models.Model):
    type = models.ForeignKey(Types, on_delete=models.CASCADE)
    order = models.PositiveIntegerField(default=0)
    template = models.ForeignKey(
        Templates, on_delete=models.CASCADE, null=True, blank=True)
    form = models.ForeignKey(
        Forms, on_delete=models.CASCADE, null=True, blank=True)

    class Meta:
        db_table = 'questions'
        ordering = ['order']

    def get_setting_value(self, setting_name, default=None):
        """Получает значение настройки по имени"""
        try:
            setting = QuestionSettings.objects.get(
                question=self,
                setting__name=setting_name
            )
            return setting.value
        except QuestionSettings.DoesNotExist:
            return default

    def get_all_settings(self):
        """Получает все настройки вопроса в виде словаря"""
        settings_dict = {}
        settings = QuestionSettings.objects.filter(question=self)
        for setting in settings:
            settings_dict[setting.setting.name] = setting.value
        return settings_dict

    def get_text(self):
        """Получает текст вопроса из настроек"""
        return self.get_setting_value('text', '')


class QuestionSettings(models.Model):
    setting = models.ForeignKey(Settings, on_delete=models.CASCADE)
    question = models.ForeignKey(Questions, on_delete=models.CASCADE)
    value = models.TextField(blank=True, null=True)

    class Meta:
        db_table = 'question_settings'
        unique_together = ('setting', 'question')


class QuestionLogic(models.Model):
    form = models.ForeignKey(
        Forms, on_delete=models.CASCADE, related_name='question_logics')
    source_question = models.ForeignKey(
        Questions, on_delete=models.CASCADE, related_name='source_logics')
    target_question = models.ForeignKey(
        Questions, on_delete=models.CASCADE, related_name='target_logics')
    condition_value = models.TextField(blank=True, null=True)
    condition_type = models.CharField(max_length=50, default='equals')
    order = models.PositiveIntegerField(default=0)
    action = models.CharField(max_length=20, default='show')

    class Meta:
        db_table = 'question_logic'
        ordering = ['order']
        unique_together = ['form', 'source_question', 'target_question']

    def get_condition_display(self):
        """Возвращает читаемое описание условия"""
        if not self.condition_value:
            return 'Всегда'
        try:
            conditions = json.loads(self.condition_value)
            if isinstance(conditions, list):
                values = [c.get('value', '') for c in conditions]
                return f"если ответ = {', '.join(values)}"
        except:
            pass
        return f'если ответ = {self.condition_value}'

    def get_condition_display_list(self):
        """Возвращает список читаемых условий"""
        if not self.condition_value:
            return []
        try:
            conditions = json.loads(self.condition_value)
            return [c.get('value', '') for c in conditions if c.get('value')]
        except:
            return [self.condition_value] if self.condition_value else []
