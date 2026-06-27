## Конструктор форм для создания и проведения опросов с подсистемой анализа данных респондентов

### Описание проекта

Данный проект представляет собой веб-приложение на фреймворке Django. Включает в себя 4 модуля:
- модуль конструктора форм
- модуль проведения опросов
- модуль управления пользователями
- модуль аналитики ответов респондентов

---

### Инструкция по установке и развертыванию
#### 1. Предварительная подготовка

- Установите Python 3.14.2 с официального сайта https://www.python.org/downloads/
- Установите Git с официального сайта https://git-scm.com/downloads

#### 2. Клонирование репозитория

Пропишите команды в терминале git bash:

```bash
git clone https://github.com/DepartmentOfSoftwareEngineeringFEFU/B9122-09.03.04-Ivanov-Medushevskaya.git
cd form_constructor
```


#### 3. Создание и активация виртуального окружения

Создайте виртуальное окружение для изоляции зависимостей:

```bash
python -m venv venv
```

Активируйте окружение:

```bash
. venv\Scripts\activate
```

#### 4. Установка зависимостей

Установите все необходимые пакеты из файла зависимостей:

```bash
pip install -r requirements.txt
```


#### 5. Скачивание модели ruBERT
Введите в терминале команду для скачивания модели:
```bash
hf download --repo-type model seara/rubert-tiny2-russian-sentiment --local-dir ./models_cache/rubert-tiny2-sentiment
```

#### 6. Настройка БД

Примените миграции:

```bash
python manage.py makemigrations users forms answers
python manage.py migrate
```

#### 7. Предзаполнение БД

Введите в терминал команду:
```bash
python upload_db.py
```

#### 8. Запуск сервера разработки

Запустите встроенный сервер Django:

```bash
python manage.py runserver
```

Приложение будет доступно по адресу `http://127.0.0.1:8000` по умолчанию.

