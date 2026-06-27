from django import forms
from .models import Forms, Templates
from django.utils import timezone


class FormsCreateForm(forms.ModelForm):
    title = forms.CharField(
        label='Название опроса *',
        required=True,
        error_messages={
            'required': 'Обязательное поле. Пожалуйста, введите название опроса.',
        },
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Введите название опроса',
            'autofocus': True
        })
    )

    date_end = forms.DateTimeField(
        label='Дата окончания опроса',
        required=False,
        widget=forms.DateTimeInput(
            attrs={
                'type': 'datetime-local',
                'class': 'form-control',
                'placeholder': 'Дата окончания опроса'
            }
        ),
        help_text='Если не указана, опрос будет бессрочным'
    )

    template = forms.ModelChoiceField(
        queryset=Templates.objects.all(),
        label='Шаблон опроса *',
        required=True,
        error_messages={
            'required': 'Обязательное поле. Пожалуйста, выберите шаблон.',
        },
        widget=forms.Select(attrs={
            'class': 'form-select'
        }),
        empty_label="Выберите шаблон...",
        help_text='Выберите тип шаблона для вашего опроса'
    )

    max_attempts = forms.ChoiceField(
        label='Количество попыток',
        required=False,
        choices=[
            (0, 'Без ограничений'),
            (1, '1 попытка'),
            (2, '2 попытки'),
            (3, '3 попытки'),
            (5, '5 попыток'),
            (10, '10 попыток'),
        ],
        initial=0,
        widget=forms.Select(attrs={
            'class': 'form-select'
        })
    )

    allow_anonymous = forms.BooleanField(
        label='Разрешить анонимное прохождение',
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={
            'class': 'form-check-input'
        })
    )

    class Meta:
        model = Forms
        fields = ['title', 'template', 'date_end',
                  'max_attempts', 'allow_anonymous']

    def clean_title(self):
        title = self.cleaned_data['title']
        if len(title.strip()) < 3:
            raise forms.ValidationError(
                'Название должно содержать минимум 3 символа')
        return title.strip()

    def clean_date_end(self):
        date_end = self.cleaned_data['date_end']
        if date_end and date_end <= timezone.now():
            raise forms.ValidationError('Дата окончания должна быть в будущем')
        return date_end
