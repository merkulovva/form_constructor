import logging
import re
from functools import lru_cache
from typing import Dict, Any, List
from django.core.cache import cache
from .sentiment_config import SENTIMENT_CONFIG

logger = logging.getLogger(__name__)

_sentiment_pipeline = None
_model_loaded = False
_model_load_error = None


def clean_text(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r'[^\w\s.,!?;:-]', '', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def load_sentiment_model():
    global _sentiment_pipeline, _model_loaded, _model_load_error

    if _model_loaded:
        return _sentiment_pipeline

    if _model_load_error is not None:
        logger.warning(
            f"Ранее была ошибка загрузки модели: {_model_load_error}")
        return None

    if not SENTIMENT_CONFIG['USE_ML']:
        logger.info("ML модель отключена в настройках")
        return None

    try:
        from transformers import pipeline

        logger.info(
            f"Загрузка модели сентимент-анализа: {SENTIMENT_CONFIG['MODEL_NAME']}")

        device = -1
        if SENTIMENT_CONFIG['USE_GPU']:
            try:
                import torch
                device = 0 if torch.cuda.is_available() else -1
                if device == 0:
                    logger.info("Используется GPU")
                else:
                    logger.info("GPU не доступен, используется CPU")
            except ImportError:
                logger.info(
                    "PyTorch не установлен или CUDA не доступен, используется CPU")
                device = -1

        _sentiment_pipeline = pipeline(
            "sentiment-analysis",
            model=SENTIMENT_CONFIG['MODEL_NAME'],
            tokenizer=SENTIMENT_CONFIG['MODEL_NAME'],
            device=device,
            truncation=True,
            max_length=SENTIMENT_CONFIG['MAX_LENGTH']
        )

        _model_loaded = True
        logger.info("Модель успешно загружена")
        return _sentiment_pipeline

    except ImportError as e:
        _model_load_error = f"transformers не установлен: {e}"
        logger.error(_model_load_error)
        return None
    except Exception as e:
        _model_load_error = str(e)
        logger.error(f"Ошибка загрузки модели: {e}")
        return None


def analyze_sentiment_ml(text: str) -> Dict[str, Any]:
    if not text or not text.strip():
        return {
            'sentiment': 'neutral',
            'score': 0.0,
            'confidence': 0.0,
            'model_used': 'empty'
        }

    cache_key = f"sentiment_{hash(text)}_{len(text)}"
    cached_result = cache.get(cache_key)
    if cached_result is not None:
        return cached_result

    pipeline = load_sentiment_model()

    if pipeline is None:
        logger.warning(f"Модель недоступна для текста: {text[:100]}")
        return {
            'sentiment': 'neutral',
            'score': 0.0,
            'confidence': 0.0,
            'model_used': 'none',
            'error': 'Модель недоступна'
        }

    try:
        clean_text_input = clean_text(text)
        if not clean_text_input:
            return {
                'sentiment': 'neutral',
                'score': 0.0,
                'confidence': 0.0,
                'model_used': 'empty'
            }

        max_chars = SENTIMENT_CONFIG['MAX_LENGTH'] * 4
        if len(clean_text_input) > max_chars:
            clean_text_input = clean_text_input[:max_chars]

        result = pipeline([clean_text_input])[0]

        label = result['label'].lower()
        confidence = result['score']

        sentiment_map = {
            'positive': 'positive',
            'negative': 'negative',
            'neutral': 'neutral'
        }
        sentiment = sentiment_map.get(label, 'neutral')

        if sentiment == 'positive':
            score = confidence
        elif sentiment == 'negative':
            score = -confidence
        else:
            score = 0.0

        result_dict = {
            'sentiment': sentiment,
            'score': round(score, 4),
            'confidence': round(confidence, 4),
            'model_used': 'transformers',
            'raw_label': label
        }

        cache.set(cache_key, result_dict, SENTIMENT_CONFIG['CACHE_TIMEOUT'])

        return result_dict

    except Exception as e:
        logger.error(f"Ошибка при анализе текста: {e}\nТекст: {text[:200]}")
        return {
            'sentiment': 'neutral',
            'score': 0.0,
            'confidence': 0.0,
            'model_used': 'error',
            'error': str(e)
        }


@lru_cache(maxsize=SENTIMENT_CONFIG['MEMORY_CACHE_SIZE'])
def analyze_sentiment_with_cache(text: str) -> Dict[str, Any]:
    return analyze_sentiment_ml(text)


def batch_analyze_sentiment(texts: List[str]) -> List[Dict[str, Any]]:
    if not texts:
        return []

    pipeline = load_sentiment_model()

    if pipeline is None:
        logger.warning("Пакетный анализ невозможен: модель не загружена")
        return [
            {
                'sentiment': 'neutral',
                'score': 0.0,
                'confidence': 0.0,
                'model_used': 'none',
                'error': 'Модель недоступна'
            }
            for _ in texts
        ]

    try:
        processed_texts = []
        for text in texts:
            if text and text.strip():
                clean_txt = clean_text(text)
                if len(clean_txt) > SENTIMENT_CONFIG['MAX_LENGTH'] * 4:
                    clean_txt = clean_txt[:SENTIMENT_CONFIG['MAX_LENGTH'] * 4]
                processed_texts.append(clean_txt if clean_txt else "")
            else:
                processed_texts.append("")

        results = pipeline(processed_texts)

        analyzed = []
        for i, result in enumerate(results):
            if not processed_texts[i]:
                analyzed.append({
                    'sentiment': 'neutral',
                    'score': 0.0,
                    'confidence': 0.0,
                    'model_used': 'transformers'
                })
                continue

            label = result['label'].lower()
            confidence = result['score']

            if label == 'positive':
                sentiment = 'positive'
                score = confidence
            elif label == 'negative':
                sentiment = 'negative'
                score = -confidence
            else:
                sentiment = 'neutral'
                score = 0.0

            analyzed.append({
                'sentiment': sentiment,
                'score': round(score, 4),
                'confidence': round(confidence, 4),
                'model_used': 'transformers',
                'raw_label': label
            })

        return analyzed

    except Exception as e:
        logger.error(f"Ошибка пакетного анализа: {e}")
        return [
            {
                'sentiment': 'neutral',
                'score': 0.0,
                'confidence': 0.0,
                'model_used': 'error',
                'error': str(e)
            }
            for _ in texts
        ]
