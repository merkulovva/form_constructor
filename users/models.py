from django.db import models
from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    user_id = models.AutoField(primary_key=True)
    email = models.EmailField(unique=True)
    theme = models.CharField(
        max_length=20,
        choices=[
            ('light', 'Светлая'),
            ('dark', 'Тёмная'),
            ('high-contrast', 'Высокая контрастность'),
        ],
        default='light',
        verbose_name='Тема оформления'
    )

    class Meta:
        db_table = 'users'
