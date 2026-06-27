from django import forms
from django.core.validators import MinValueValidator, MaxValueValidator
import json


class AnswerForm(forms.Form):
    """Форма для ответа на один вопрос"""

    def __init__(self, *args, **kwargs):
        self.question = kwargs.pop('question')
        prefix = kwargs.pop('prefix', None)
        super().__init__(*args, **kwargs)

        if prefix:
            self.prefix = prefix

        self.settings = self.question.get_all_settings()
        self.question_type = self.question.type.name_slug if self.question.type else 'text'

        print(
            f"DEBUG: Initializing AnswerForm for question {self.question.id}, type: {self.question_type}")
        print(f"DEBUG: Settings: {self.settings}")

        self.fields['answer'] = self.create_answer_field()

        self.fields['answer'].widget.attrs.update({
            'id': f'id_answer_{self.question.id}',
        })

    def create_answer_field(self):
        """Создает поле для ответа в зависимости от типа вопроса"""
        required = self.settings.get('is_required', 'true').lower() == 'true'

        if self.question_type == 'static':
            return forms.CharField(
                required=False,
                widget=forms.HiddenInput(),
                initial=''
            )

        # Текстовое поле
        elif self.question_type == 'text':
            return self.create_text_field(required)

        # Выбор (единичный/множественный)
        elif self.question_type == 'choice':
            return self.create_choice_field(required)

        # Число/Шкала
        elif self.question_type == 'numeric':
            view_type = self.settings.get('view_type', '1')
            if view_type == '2':
                return self.create_scale_field(required)
            else:  # Число
                return self.create_number_field(required)

        # Дата/Время
        elif self.question_type == 'datetime':
            return self.create_datetime_field(required)

        # Файл
        elif self.question_type == 'file':
            return self.create_file_field(required)

        # Матрица
        elif self.question_type == 'matrix':
            return forms.CharField(
                required=required,
                widget=forms.HiddenInput()
            )

        # Ранжирование
        elif self.question_type == 'ranking':
            return self.create_ranking_field(required)

        # По умолчанию
        else:
            return forms.CharField(
                required=required,
                widget=forms.TextInput(attrs={'class': 'form-control'}),
                error_messages={'required': 'Это поле обязательно'}
            )

    def create_text_field(self, required):
        """Создает текстовое поле"""
        view_type = self.settings.get('view_type', '1')

        if view_type == '2':
            return forms.CharField(
                required=required,
                widget=forms.Textarea(attrs={
                    'class': 'form-control',
                    'rows': 4,
                    'placeholder': 'Введите текст...'
                }),
                error_messages={'required': 'Это поле обязательно'}
            )
        else:
            return forms.CharField(
                required=required,
                widget=forms.TextInput(attrs={
                    'class': 'form-control',
                    'placeholder': 'Введите текст...'
                }),
                error_messages={'required': 'Это поле обязательно'}
            )

    def create_choice_field(self, required):
        """Создает поле для выбора вариантов"""
        variants = []

        # Получаем варианты из настроек
        if 'variant_point' in self.settings:
            try:
                variants_data = json.loads(self.settings['variant_point'])
                print(
                    f"DEBUG: Variants data for question {self.question.id}: {variants_data}")

                variants = [(v['text'], v['text'])
                            for v in variants_data if v.get('text')]

            except (json.JSONDecodeError, KeyError, TypeError) as e:
                print(f"DEBUG: Error parsing variants: {e}")
                variants = []

        if not variants:
            print(
                f"DEBUG: No variants found for question {self.question.id}, using default")
            variants = [('1', 'Да'), ('2', 'Нет')]

        view_type = self.settings.get('view_type', '1')

        if view_type == '2':
            return forms.MultipleChoiceField(
                choices=variants,
                required=required,
                widget=forms.CheckboxSelectMultiple(
                    attrs={'class': 'form-check-input'}),
                error_messages={'required': 'Выберите хотя бы один вариант'}
            )
        else:
            return forms.ChoiceField(
                choices=variants,
                required=required,
                widget=forms.RadioSelect(attrs={'class': 'form-check-input'}),
                error_messages={'required': 'Выберите один из вариантов'}
            )

    def create_scale_field(self, required):
        """Создает поле для числового вопроса в виде шкалы"""
        try:
            min_val = self.settings.get('min', '0')
            max_val = self.settings.get('max', '100')

            try:
                min_val = int(min_val) if min_val and min_val != '' else 0
            except (ValueError, TypeError):
                min_val = 0

            try:
                max_val = int(max_val) if max_val and max_val != '' else 100
            except (ValueError, TypeError):
                max_val = 100

            left_label = self.settings.get('left_label', '')
            right_label = self.settings.get('right_label', '')

            field = forms.IntegerField(
                required=required,
                min_value=min_val,
                max_value=max_val,
                widget=forms.NumberInput(attrs={
                    'type': 'range',
                    'class': 'form-range',
                    'min': min_val,
                    'max': max_val,
                    'step': 1,
                    'data-left-label': left_label,
                    'data-right-label': right_label,
                })
            )
            return field
        except Exception as e:
            print(f"Error creating scale field: {e}")
            return forms.IntegerField(
                required=required,
                widget=forms.NumberInput(attrs={'class': 'form-control'})
            )

    def create_number_field(self, required):
        """Создает поле для числа"""
        min_val = self.settings.get('min')
        max_val = self.settings.get('max')
        integer_only = self.settings.get(
            'integer_only', 'true').lower() == 'true'

        widget_attrs = {'class': 'form-control'}
        validators = []

        min_val_float = None
        if min_val and min_val != '':
            try:
                min_val_float = float(min_val)
                validators.append(MinValueValidator(min_val_float))
                widget_attrs['min'] = min_val_float
            except (ValueError, TypeError):
                pass

        max_val_float = None
        if max_val and max_val != '':
            try:
                max_val_float = float(max_val)
                validators.append(MaxValueValidator(max_val_float))
                widget_attrs['max'] = max_val_float
            except (ValueError, TypeError):
                pass

        if integer_only:
            field_class = forms.IntegerField
            widget_attrs['step'] = '1'
            error_messages = {
                'required': 'Введите число',
                'invalid': 'Число должно быть целым'
            }
        else:
            field_class = forms.FloatField
            widget_attrs['step'] = '0.01'
            error_messages = {
                'required': 'Введите число',
                'invalid': 'Введите число (можно с десятичной частью)'
            }

        if min_val_float is not None:
            error_messages['min_value'] = f'Число должно находиться в диапазоне [{min_val_float}, {max_val_float if max_val_float is not None else "∞"}]'
        if max_val_float is not None:
            range_start = min_val_float if min_val_float is not None else '-∞'
            error_messages[
                'max_value'] = f'Число должно находиться в диапазоне [{range_start}, {max_val_float}]'

        return field_class(
            required=required,
            validators=validators,
            widget=forms.NumberInput(attrs=widget_attrs),
            error_messages=error_messages
        )

    def create_datetime_field(self, required):
        """Создает поле для даты/времени"""
        view_type = self.settings.get('view_type', '1')

        if view_type == '2':
            return forms.TimeField(
                required=required,
                widget=forms.TimeInput(attrs={
                    'class': 'form-control',
                    'type': 'time'
                }),
                error_messages={
                    'required': 'Укажите время',
                    'invalid': 'Введите корректное время'
                }
            )
        elif view_type == '3':
            return forms.DateTimeField(
                required=required,
                widget=forms.DateTimeInput(attrs={
                    'class': 'form-control',
                    'type': 'datetime-local'
                }),
                error_messages={
                    'required': 'Укажите дату и время',
                    'invalid': 'Введите корректную дату и время'
                }
            )
        else:
            return forms.DateField(
                required=required,
                widget=forms.DateInput(attrs={
                    'class': 'form-control',
                    'type': 'date'
                }),
                error_messages={
                    'required': 'Укажите дату',
                    'invalid': 'Введите корректную дату'
                }
            )

    def create_file_field(self, required):
        """Создает поле для загрузки файлов"""
        return forms.FileField(
            required=required,
            widget=forms.FileInput(attrs={'class': 'form-control'}),
            error_messages={
                'required': 'Прикрепите файл',
                'invalid': 'Ошибка загрузки файла',
                'empty': 'Выберите файл для загрузки'
            }
        )

    def create_ranking_field(self, required):
        """Создает поле для ранжирования"""
        variants = []
        if 'variant_point' in self.settings:
            try:
                variants_data = json.loads(self.settings['variant_point'])
                variants = [v['text'] for v in variants_data if v.get('text')]
            except (json.JSONDecodeError, KeyError, TypeError) as e:
                print(f"DEBUG Ranking field error: {e}")
                variants = ['Вариант 1', 'Вариант 2', 'Вариант 3']

        print(
            f"DEBUG Ranking field for question {self.question.id}: variants = {variants}")

        return forms.CharField(
            required=required,
            widget=forms.HiddenInput(attrs={
                'class': 'ranking-value-input',
                'data-variants': json.dumps(variants, ensure_ascii=False)
            }),
            error_messages={'required': 'Выполните ранжирование вариантов'}
        )

    def clean_answer(self):
        """Дополнительная валидация ответа"""
        answer = self.cleaned_data.get('answer')

        if self.question_type == 'file' and answer:
            if answer.size > 10 * 1024 * 1024:
                raise forms.ValidationError(
                    'Размер файла не должен превышать 10 МБ')

        if self.question_type == 'numeric' and answer is not None:
            min_val = self.settings.get('min')
            max_val = self.settings.get('max')
            integer_only = self.settings.get(
                'integer_only', 'true').lower() == 'true'

            if integer_only:
                try:
                    if not isinstance(answer, int) and answer != int(answer):
                        raise forms.ValidationError('Число должно быть целым')
                except (TypeError, ValueError):
                    raise forms.ValidationError('Число должно быть целым')

            if min_val and min_val != '':
                try:
                    min_val_float = float(min_val)
                    if answer < min_val_float:
                        max_display = max_val if max_val and max_val != '' else '∞'
                        raise forms.ValidationError(
                            f'Число должно находиться в диапазоне [{min_val_float}, {max_display}]')
                except (ValueError, TypeError):
                    pass

            if max_val and max_val != '':
                try:
                    max_val_float = float(max_val)
                    if answer > max_val_float:
                        min_display = min_val if min_val and min_val != '' else '-∞'
                        raise forms.ValidationError(
                            f'Число должно находиться в диапазоне [{min_display}, {max_val_float}]')
                except (ValueError, TypeError):
                    pass

        if self.question_type == 'ranking' and answer:
            try:
                ranking_data = json.loads(answer)
                if not isinstance(ranking_data, list) or len(ranking_data) == 0:
                    raise forms.ValidationError(
                        'Неверный формат данных ранжирования')
            except json.JSONDecodeError:
                raise forms.ValidationError('Ошибка в данных ранжирования')

        return answer
