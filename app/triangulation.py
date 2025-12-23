"""
Триангуляция для определения местоположения подземного толчка
"""
import numpy as np
from typing import List, Dict, Tuple, Optional
from app.utils import haversine_distance, calculate_bearing


class TriangulationSolver:
    """Класс для решения задачи триангуляции на основе данных с датчиков"""
    
    def __init__(self):
        """Инициализация решателя триангуляции"""
        pass
    
    def calculate_time_difference(self,
                                 arrival_time1: float,
                                 arrival_time2: float) -> float:
        """
        Вычисляет разницу во времени прибытия волн
        
        Args:
            arrival_time1, arrival_time2: Времена прибытия на две станции
        
        Returns:
            Разница во времени (секунды)
        """
        return abs(arrival_time1 - arrival_time2)
    
    def trilateration(self,
                     station1: Dict,
                     station2: Dict,
                     station3: Dict) -> Optional[Tuple[float, float]]:
        """
        Решает задачу трилатерации на основе времен прибытия волн
        
        Args:
            station1, station2, station3: Данные с трех станций
                Каждая должна содержать: latitude, longitude, arrival_time, distance
        
        Returns:
            Кортеж (latitude, longitude) или None если решение не найдено
        """
        try:
            # Извлекаем координаты станций
            lat1, lon1 = station1['latitude'], station1['longitude']
            lat2, lon2 = station2['latitude'], station2['longitude']
            lat3, lon3 = station3['latitude'], station3['longitude']
            
            # Используем расстояния из данных станций
            # Если расстояния не указаны, вычисляем на основе времени прибытия
            if 'distance' in station1 and station1['distance'] > 0:
                r1 = station1['distance']
            else:
                # Оцениваем расстояние на основе времени прибытия
                # Скорость P-волны ~6 км/с
                time_diff = station1.get('arrival_time', 0) - station1.get('earthquake_time', 0)
                r1 = max(time_diff * 6.0, 1.0)
            
            if 'distance' in station2 and station2['distance'] > 0:
                r2 = station2['distance']
            else:
                time_diff = station2.get('arrival_time', 0) - station2.get('earthquake_time', 0)
                r2 = max(time_diff * 6.0, 1.0)
            
            if 'distance' in station3 and station3['distance'] > 0:
                r3 = station3['distance']
            else:
                time_diff = station3.get('arrival_time', 0) - station3.get('earthquake_time', 0)
                r3 = max(time_diff * 6.0, 1.0)
            
            # Преобразуем координаты в метры (приблизительно)
            # 1 градус широты ≈ 111 км
            # 1 градус долготы ≈ 111 км * cos(широта)
            
            # Используем среднюю широту для преобразования
            avg_lat = (lat1 + lat2 + lat3) / 3.0
            lat_to_m = 111000  # метров в градусе широты
            lon_to_m = 111000 * np.cos(np.radians(avg_lat))
            
            # Преобразуем координаты в метры относительно первой станции
            x1, y1 = 0.0, 0.0
            x2 = (lon2 - lon1) * lon_to_m
            y2 = (lat2 - lat1) * lat_to_m
            x3 = (lon3 - lon1) * lon_to_m
            y3 = (lat3 - lat1) * lat_to_m
            
            # Решаем систему уравнений трилатерации
            # (x - x1)^2 + (y - y1)^2 = r1^2
            # (x - x2)^2 + (y - y2)^2 = r2^2
            # (x - x3)^2 + (y - y3)^2 = r3^2
            
            # Упрощаем, вычитая первое уравнение из остальных
            A = 2 * (x2 - x1)
            B = 2 * (y2 - y1)
            C = r1**2 - r2**2 - x1**2 + x2**2 - y1**2 + y2**2
            
            D = 2 * (x3 - x1)
            E = 2 * (y3 - y1)
            F = r1**2 - r3**2 - x1**2 + x3**2 - y1**2 + y3**2
            
            # Решаем систему линейных уравнений
            # A*x + B*y = C
            # D*x + E*y = F
            
            det = A * E - B * D
            
            if abs(det) < 1e-10:
                # Система вырождена, используем альтернативный метод
                return self._alternative_trilateration(lat1, lon1, r1,
                                                      lat2, lon2, r2,
                                                      lat3, lon3, r3)
            
            x = (C * E - B * F) / det
            y = (A * F - C * D) / det
            
            # Преобразуем обратно в градусы
            result_lon = lon1 + x / lon_to_m
            result_lat = lat1 + y / lat_to_m
            
            return (result_lat, result_lon)
        
        except Exception as e:
            print(f"Ошибка при трилатерации: {e}")
            return None
    
    def _alternative_trilateration(self,
                                  lat1: float, lon1: float, r1: float,
                                  lat2: float, lon2: float, r2: float,
                                  lat3: float, lon3: float, r3: float) -> Optional[Tuple[float, float]]:
        """
        Альтернативный метод трилатерации через итеративное решение
        """
        # Начальное приближение - центр тяжести станций
        init_lat = (lat1 + lat2 + lat3) / 3.0
        init_lon = (lon1 + lon2 + lon3) / 3.0
        
        # Итеративное уточнение
        for _ in range(10):
            # Вычисляем расстояния от текущей точки до станций
            d1 = haversine_distance(init_lat, init_lon, lat1, lon1)
            d2 = haversine_distance(init_lat, init_lon, lat2, lon2)
            d3 = haversine_distance(init_lat, init_lon, lat3, lon3)
            
            # Вычисляем ошибки
            err1 = d1 - r1
            err2 = d2 - r2
            err3 = d3 - r3
            
            # Вычисляем градиенты и корректируем позицию
            # Упрощенный градиентный спуск
            correction_lat = (err1 * (init_lat - lat1) / max(d1, 1) +
                            err2 * (init_lat - lat2) / max(d2, 1) +
                            err3 * (init_lat - lat3) / max(d3, 1)) * 0.01
            
            correction_lon = (err1 * (init_lon - lon1) / max(d1, 1) +
                            err2 * (init_lon - lon2) / max(d2, 1) +
                            err3 * (init_lon - lon3) / max(d3, 1)) * 0.01
            
            init_lat -= correction_lat
            init_lon -= correction_lon
        
        return (init_lat, init_lon)
    
    def locate_earthquake(self,
                         station_data: List[Dict]) -> Optional[Dict]:
        """
        Определяет местоположение землетрясения на основе данных с станций
        
        Args:
            station_data: Список данных с станций
                Каждый элемент должен содержать:
                - latitude, longitude: координаты станции
                - arrival_time: время прибытия волны
                - distance: расстояние до эпицентра (опционально)
        
        Returns:
            Словарь с результатами локализации или None
        """
        if len(station_data) < 3:
            return None
        
        # Берем первые три станции
        stations = station_data[:3]
        
        # Выполняем трилатерацию
        result = self.trilateration(stations[0], stations[1], stations[2])
        
        if result is None:
            return None
        
        result_lat, result_lon = result
        
        # Вычисляем точность (расстояние до ближайшей станции)
        min_distance = min([
            haversine_distance(result_lat, result_lon,
                             s['latitude'], s['longitude'])
            for s in stations
        ])
        
        # Вычисляем среднюю ошибку
        errors = []
        for station in stations:
            if 'distance' in station:
                calculated_dist = haversine_distance(
                    result_lat, result_lon,
                    station['latitude'], station['longitude']
                )
                error = abs(calculated_dist - station['distance'])
                errors.append(error)
        
        avg_error = np.mean(errors) if errors else min_distance
        
        return {
            'latitude': float(result_lat),
            'longitude': float(result_lon),
            'accuracy_km': float(avg_error),
            'min_distance_to_station': float(min_distance),
            'stations_used': int(len(stations))
        }

