"""
Конфигурация приложения
"""
import os

# Базовые настройки
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')

# USGS API настройки
USGS_API_BASE_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"
USGS_API_FORMAT = "geojson"

# Настройки для получения данных
MIN_MAGNITUDE = 2.0  # Минимальная магнитуда для анализа
MAX_RADIUS_KM = 500  # Максимальный радиус поиска датчиков
UPDATE_INTERVAL_SECONDS = 60  # Интервал обновления данных (секунды)

# Настройки FFT
SAMPLE_RATE = 100  # Частота дискретизации (Гц)
WINDOW_SIZE = 1024  # Размер окна для FFT

# Точность определения местоположения
TARGET_ACCURACY_KM = 50  # Целевая точность (км)

# Flask настройки
FLASK_HOST = "0.0.0.0"
FLASK_PORT = 5000
FLASK_DEBUG = True

