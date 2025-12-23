"""
Клиент для работы с USGS API
"""
import requests
import time
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import sys
import os

# Добавляем родительскую директорию в путь для импорта config
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config


class USGSAPIClient:
    """Клиент для получения данных о землетрясениях из USGS API"""
    
    def __init__(self):
        self.base_url = config.USGS_API_BASE_URL
        self.format = config.USGS_API_FORMAT
    
    def get_recent_earthquakes(self, 
                               min_magnitude: float = None,
                               max_magnitude: float = None,
                               hours: int = 24) -> List[Dict]:
        """
        Получает недавние землетрясения
        
        Args:
            min_magnitude: Минимальная магнитуда
            max_magnitude: Максимальная магнитуда
            hours: Количество часов назад для поиска
        
        Returns:
            Список землетрясений
        """
        if min_magnitude is None:
            min_magnitude = config.MIN_MAGNITUDE
        
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(hours=hours)
        
        params = {
            'format': self.format,
            'starttime': start_time.strftime('%Y-%m-%dT%H:%M:%S'),
            'endtime': end_time.strftime('%Y-%m-%dT%H:%M:%S'),
            'minmagnitude': min_magnitude,
            'orderby': 'time',
            'limit': 100
        }

        if max_magnitude is not None:
            params['maxmagnitude'] = max_magnitude
        
        try:
            response = requests.get(self.base_url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            earthquakes = []
            if 'features' in data:
                for feature in data['features']:
                    props = feature.get('properties', {})
                    coords = feature.get('geometry', {}).get('coordinates', [])
                    
                    if len(coords) >= 2:
                        earthquake = {
                            'id': feature.get('id', ''),
                            'time': props.get('time', 0),
                            'magnitude': props.get('mag', 0),
                            'place': props.get('place', ''),
                            'longitude': coords[0],
                            'latitude': coords[1],
                            'depth': coords[2] if len(coords) > 2 else 0,
                            'url': props.get('url', ''),
                            'updated': props.get('updated', 0)
                        }
                        earthquakes.append(earthquake)
            
            return earthquakes
        
        except requests.RequestException as e:
            print(f"Ошибка при получении данных: {e}")
            return []
    
    def get_earthquakes_in_region(self,
                                  center_lat: float,
                                  center_lon: float,
                                  max_radius_km: float = None,
                                  min_magnitude: float = None,
                                  max_magnitude: float = None,
                                  hours: int = 24) -> List[Dict]:
        """
        Получает землетрясения в заданной области
        
        Args:
            center_lat, center_lon: Центральные координаты
            max_radius_km: Максимальный радиус в километрах
            min_magnitude: Минимальная магнитуда
            max_magnitude: Максимальная магнитуда
            hours: Количество часов назад
        
        Returns:
            Список землетрясений в области
        """
        if max_radius_km is None:
            max_radius_km = config.MAX_RADIUS_KM
        if min_magnitude is None:
            min_magnitude = config.MIN_MAGNITUDE
        
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(hours=hours)
        
        params = {
            'format': self.format,
            'starttime': start_time.strftime('%Y-%m-%dT%H:%M:%S'),
            'endtime': end_time.strftime('%Y-%m-%dT%H:%M:%S'),
            'minmagnitude': min_magnitude,
            'latitude': center_lat,
            'longitude': center_lon,
            'maxradiuskm': max_radius_km,
            'orderby': 'time',
            'limit': 50
        }

        if max_magnitude is not None:
            params['maxmagnitude'] = max_magnitude
        
        try:
            response = requests.get(self.base_url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            earthquakes = []
            if 'features' in data:
                for feature in data['features']:
                    props = feature.get('properties', {})
                    coords = feature.get('geometry', {}).get('coordinates', [])
                    
                    if len(coords) >= 2:
                        earthquake = {
                            'id': feature.get('id', ''),
                            'time': props.get('time', 0),
                            'magnitude': props.get('mag', 0),
                            'place': props.get('place', ''),
                            'longitude': coords[0],
                            'latitude': coords[1],
                            'depth': coords[2] if len(coords) > 2 else 0,
                            'url': props.get('url', ''),
                            'updated': props.get('updated', 0)
                        }
                        earthquakes.append(earthquake)
            
            return earthquakes
        
        except requests.RequestException as e:
            print(f"Ошибка при получении данных: {e}")
            return []
    
    def get_seismic_stations(self, 
                            center_lat: float,
                            center_lon: float,
                            max_radius_km: float = None) -> List[Dict]:
        """
        Получает информацию о сейсмических станциях в области
        
        Примечание: USGS API не предоставляет прямой доступ к станциям,
        поэтому мы используем данные о землетрясениях как точки датчиков
        или симулируем станции на основе известных мест
        
        Args:
            center_lat, center_lon: Центральные координаты
            max_radius_km: Максимальный радиус
        
        Returns:
            Список станций
        """
        if max_radius_km is None:
            max_radius_km = config.MAX_RADIUS_KM
        
        # Получаем землетрясения в области - используем их как точки для симуляции станций
        earthquakes = self.get_earthquakes_in_region(
            center_lat, center_lon, max_radius_km, 
            min_magnitude=1.0, hours=168  # За неделю
        )
        
        # Создаем "станции" на основе мест землетрясений
        # В реальном проекте здесь был бы доступ к реальным станциям
        stations = []
        seen_locations = set()
        
        for eq in earthquakes[:20]:  # Берем первые 20 для разнообразия
            # Округляем координаты для группировки близких точек
            lat_rounded = round(eq['latitude'], 1)
            lon_rounded = round(eq['longitude'], 1)
            location_key = (lat_rounded, lon_rounded)
            
            if location_key not in seen_locations:
                seen_locations.add(location_key)
                station = {
                    'id': f"STATION_{len(stations)+1}",
                    'name': f"Seismic Station {len(stations)+1}",
                    'latitude': lat_rounded,
                    'longitude': lon_rounded,
                    'elevation': 0,
                    'network': 'USGS'
                }
                stations.append(station)
        
        # Если станций недостаточно, добавляем симулированные вокруг центра
        while len(stations) < 10:
            import math
            import random
            angle = random.uniform(0, 2 * math.pi)
            distance = random.uniform(10, max_radius_km / 2)
            
            # Простое преобразование расстояния в координаты
            lat_offset = distance / 111.0 * math.cos(angle)
            lon_offset = distance / (111.0 * math.cos(math.radians(center_lat))) * math.sin(angle)
            
            station = {
                'id': f"STATION_{len(stations)+1}",
                'name': f"Seismic Station {len(stations)+1}",
                'latitude': center_lat + lat_offset,
                'longitude': center_lon + lon_offset,
                'elevation': 0,
                'network': 'USGS'
            }
            stations.append(station)
        
        return stations

