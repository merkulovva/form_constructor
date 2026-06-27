from django import template
register = template.Library()


@register.filter
def get_item(container, key):
    if container is None:
        return None

    if isinstance(container, dict):
        return container.get(key)

    try:
        return container[key]
    except (IndexError, KeyError, TypeError):
        return None


@register.filter
def get_attribute(obj, attr_name):
    if obj is None or not attr_name:
        return None

    try:
        return getattr(obj, attr_name)
    except AttributeError:
        return None


@register.filter
def percentage(value, total):
    if not total:
        return 0
    try:
        return round((float(value) / float(total)) * 100, 1)
    except (ValueError, TypeError, ZeroDivisionError):
        return 0


@register.filter
def multiply(value, arg):
    try:
        return float(value) * float(arg)
    except (ValueError, TypeError):
        return 0


@register.filter
def divide(value, arg):
    try:
        if float(arg) == 0:
            return 0
        return float(value) / float(arg)
    except (ValueError, TypeError):
        return 0
