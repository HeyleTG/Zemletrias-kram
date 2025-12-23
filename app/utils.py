"""
Вспомогательные функции
"""
import math
from typing import Tuple


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Вычисляет расстояние между двумя точками на Земле по формуле гаверсинуса
    
    Args:
        lat1, lon1: Координаты первой точки
        lat2, lon2: Координаты второй точки
    
    Returns:
        Расстояние в километрах
    """
    R = 6371  # Радиус Земли в километрах
    
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlon / 2) ** 2)
    
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    distance = R * c
    
    return distance


def calculate_bearing(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Вычисляет азимут от первой точки ко второй
    
    Args:
        lat1, lon1: Координаты первой точки
        lat2, lon2: Координаты второй точки
    
    Returns:
        Азимут в градусах (0-360)
    """
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    dlon_rad = math.radians(lon2 - lon1)
    
    y = math.sin(dlon_rad) * math.cos(lat2_rad)
    x = (math.cos(lat1_rad) * math.sin(lat2_rad) -
         math.sin(lat1_rad) * math.cos(lat2_rad) * math.cos(dlon_rad))
    
    bearing = math.atan2(y, x)
    bearing = math.degrees(bearing)
    bearing = (bearing + 360) % 360
    
    return bearing


def find_closest_stations(center_lat: float, center_lon: float, 
                         stations: list, count: int = 3) -> list:
    """
    Находит ближайшие станции к заданной точке
    
    Args:
        center_lat, center_lon: Центральные координаты
        stations: Список станций с координатами
        count: Количество станций для выбора
    
    Returns:
        Список ближайших станций
    """
    stations_with_distance = []
    
    for station in stations:
        if 'latitude' in station and 'longitude' in station:
            distance = haversine_distance(
                center_lat, center_lon,
                station['latitude'], station['longitude']
            )
            station_copy = station.copy()
            station_copy['distance'] = distance
            stations_with_distance.append(station_copy)
    
    # Сортируем по расстоянию и берем первые count
    stations_with_distance.sort(key=lambda x: x['distance'])
    
    return stations_with_distance[:count]

