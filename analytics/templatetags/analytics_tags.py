from django import template
import json

register = template.Library()


@register.filter
def to_json(value):
    return json.dumps(value, ensure_ascii=False)


@register.filter
def percentage(value, total):
    if not total or total == 0:
        return 0
    return round((value / total) * 100, 1)


@register.filter
def sentiment_class(value):
    try:
        score = float(value)
        if score >= 0.2:
            return 'text-success'
        elif score <= -0.2:
            return 'text-danger'
        else:
            return 'text-secondary'
    except (ValueError, TypeError):
        return 'text-secondary'


@register.filter
def sentiment_icon(value):
    try:
        score = float(value)
        if score >= 0.2:
            return 'bi-emoji-smile'
        elif score <= -0.2:
            return 'bi-emoji-frown'
        else:
            return 'bi-emoji-neutral'
    except (ValueError, TypeError):
        return 'bi-emoji-neutral'


@register.filter
def round_to(value, decimals=2):
    try:
        return round(float(value), decimals)
    except (ValueError, TypeError):
        return value


@register.filter
def thousands_format(value):
    try:
        return "{:,}".format(int(value)).replace(",", " ")
    except (ValueError, TypeError):
        return value


@register.filter
def correlation_color(value):
    if value is None:
        return '#f8f9fa'

    abs_val = abs(value)

    if value >= 0.8:
        return '#28a745'
    elif value >= 0.5:
        return '#8bc34a'
    elif value >= 0.2:
        return '#cddc39'
    elif value >= -0.2:
        return '#9e9e9e'
    elif value >= -0.5:
        return '#ff9800'
    elif value >= -0.8:
        return '#ff5722'
    else:
        return '#dc3545'


@register.filter
def get_item(dictionary, key):
    if dictionary is None:
        return 0
    return dictionary.get(key, 0)


@register.filter
def get_nested_item(dictionary, keys):
    if not dictionary or not keys:
        return 0
    if not isinstance(keys, list):
        keys = [keys]
    result = dictionary
    for key in keys:
        if result is None:
            return 0
        result = result.get(key, 0)
    return result
