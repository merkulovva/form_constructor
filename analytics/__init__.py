default_app_config = 'analytics.apps.AnalyticsConfig'

__all__ = [
    'calculate_basic_metrics',
    'calculate_descriptive_metrics',
    'calculate_diagnostic_metrics',
    'calculate_sentiment_metrics',
    'calculate_full_analytics',
    'analyze_sentiment',
]


def calculate_basic_metrics(form):
    from .utils import calculate_basic_metrics as _calc
    return _calc(form)


def calculate_descriptive_metrics(form):
    from .utils import calculate_descriptive_metrics as _calc
    return _calc(form)


def calculate_diagnostic_metrics(form):
    from .utils import calculate_diagnostic_metrics as _calc
    return _calc(form)


def calculate_sentiment_metrics(form):
    from .utils import calculate_sentiment_metrics as _calc
    return _calc(form)


def calculate_full_analytics(form):
    from .utils import calculate_full_analytics as _calc
    return _calc(form)


def analyze_sentiment(text, use_ml=None):
    from .utils import analyze_sentiment as _analyze
    return _analyze(text, use_ml)
