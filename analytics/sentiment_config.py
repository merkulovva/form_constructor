import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SENTIMENT_CONFIG = {
    'USE_ML': True,
    'MODEL_NAME': './models_cache/rubert-tiny2-sentiment',
    'MAX_LENGTH': 512,
    'USE_GPU': True,
    'FALLBACK_ON_ERROR': False,
    'CACHE_TIMEOUT': 60 * 60 * 24 * 30,
    'MEMORY_CACHE_SIZE': 1000,
}

MODEL_CACHE_DIR = os.path.join(BASE_DIR, 'models_cache')
os.makedirs(MODEL_CACHE_DIR, exist_ok=True)

os.environ['TRANSFORMERS_CACHE'] = MODEL_CACHE_DIR
os.environ['HF_HOME'] = MODEL_CACHE_DIR
