"""
Главное Flask приложение для анализа геоактивности
"""
from flask import Flask, render_template, jsonify, request
from datetime import datetime, timedelta
import json
import os
import sys
import numpy as np

# Добавляем текущую директорию в путь
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.api_client import USGSAPIClient
from app.fourier_processor import FourierProcessor
from app.triangulation import TriangulationSolver
from app.utils import find_closest_stations, haversine_distance
import config

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'


def _to_jsonable(value):
    if isinstance(value, dict):
        return {k: _to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_jsonable(v) for v in value]
    if isinstance(value, np.generic):
        return value.item()
    return value


def _filter_earthquakes_by_country(earthquakes, country: str):
    if not country:
        return earthquakes
    country_norm = country.strip().lower()
    if not country_norm:
        return earthquakes
    filtered = []
    for eq in earthquakes:
        place = (eq.get('place') or '').lower()
        if country_norm in place:
            filtered.append(eq)
    return filtered


def _filter_earthquakes_by_max_magnitude(earthquakes, max_magnitude):
    if max_magnitude is None:
        return earthquakes
    try:
        max_mag = float(max_magnitude)
    except (TypeError, ValueError):
        return earthquakes
    filtered = []
    for eq in earthquakes:
        mag = eq.get('magnitude', None)
        try:
            mag_val = float(mag)
        except (TypeError, ValueError):
            continue
        if mag_val <= max_mag:
            filtered.append(eq)
    return filtered


def _guess_country_from_place(place: str) -> str:
    if not place:
        return ''
    parts = [p.strip() for p in str(place).split(',') if p.strip()]
    if len(parts) >= 2:
        return parts[-1]
    return ''

# Инициализация компонентов
api_client = USGSAPIClient()
fourier_processor = FourierProcessor()
triangulation_solver = TriangulationSolver()


@app.route('/')
def index():
    """Главная страница"""
    return render_template('index.html')


@app.route('/api/earthquakes', methods=['GET'])
def get_earthquakes():
    """Получение списка землетрясений"""
    try:
        center_lat = float(request.args.get('lat', 40.0))
        center_lon = float(request.args.get('lon', -120.0))
        hours = int(request.args.get('hours', 24))
        max_magnitude_raw = request.args.get('max_mag', None)
        max_magnitude = None
        if max_magnitude_raw is not None and str(max_magnitude_raw).strip() != '':
            max_magnitude = float(max_magnitude_raw)
        country = (request.args.get('country') or '').strip()
        scope = (request.args.get('scope') or 'region').strip().lower()
        if scope not in ('region', 'global'):
            scope = 'region'

        if scope == 'global':
            earthquakes = api_client.get_recent_earthquakes(
                min_magnitude=config.MIN_MAGNITUDE,
                max_magnitude=max_magnitude,
                hours=hours
            )
        else:
            earthquakes = api_client.get_earthquakes_in_region(
                center_lat, center_lon,
                max_radius_km=config.MAX_RADIUS_KM,
                min_magnitude=config.MIN_MAGNITUDE,
                max_magnitude=max_magnitude,
                hours=hours
            )

        earthquakes = _filter_earthquakes_by_country(earthquakes, country)
        earthquakes = _filter_earthquakes_by_max_magnitude(earthquakes, max_magnitude)
        
        return jsonify(_to_jsonable({
            'success': True,
            'earthquakes': earthquakes,
            'count': len(earthquakes)
        }))
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/stations', methods=['GET'])
def get_stations():
    """Получение списка сейсмических станций"""
    try:
        center_lat = float(request.args.get('lat', 40.0))
        center_lon = float(request.args.get('lon', -120.0))
        max_radius = float(request.args.get('max_radius', config.MAX_RADIUS_KM))
        
        stations = api_client.get_seismic_stations(
            center_lat, center_lon, max_radius
        )
        
        # Выбираем 3 ближайшие станции
        closest = find_closest_stations(center_lat, center_lon, stations, count=3)
        
        return jsonify({
            'success': True,
            'stations': stations,
            'closest_stations': closest,
            'count': len(stations)
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/analyze', methods=['POST'])
def analyze_earthquake():
    """Анализ землетрясения с использованием FFT и триангуляции"""
    try:
        data = request.get_json()
        
        # Получаем параметры
        earthquake_lat = float(data.get('latitude', 40.0))
        earthquake_lon = float(data.get('longitude', -120.0))
        magnitude = float(data.get('magnitude', 4.0))
        earthquake_time = data.get('time', datetime.utcnow().timestamp() * 1000)

        event_place = data.get('place', '')
        event_depth = data.get('depth', None)
        event_url = data.get('url', '')
        event_id = data.get('id', '')
        event_updated = data.get('updated', None)
        event_country = data.get('country', '') or _guess_country_from_place(event_place)
        
        # Получаем станции в области
        stations = api_client.get_seismic_stations(
            earthquake_lat, earthquake_lon, config.MAX_RADIUS_KM
        )
        closest_stations = find_closest_stations(
            earthquake_lat, earthquake_lon, stations, count=3
        )
        
        if len(closest_stations) < 3:
            return jsonify({
                'success': False,
                'error': 'Недостаточно станций для анализа'
            }), 400
        
        # Обрабатываем данные с каждой станции
        station_results = []
        for station in closest_stations:
            # Вычисляем расстояние от станции до эпицентра
            from app.utils import haversine_distance
            distance = haversine_distance(
                earthquake_lat, earthquake_lon,
                station['latitude'], station['longitude']
            )
            
            # Обрабатываем данные через FFT
            station_data = fourier_processor.process_station_data(
                station['id'],
                magnitude,
                distance,
                earthquake_time / 1000.0  # Конвертируем из миллисекунд
            )
            
            # Добавляем координаты станции
            station_data['latitude'] = station['latitude']
            station_data['longitude'] = station['longitude']
            station_data['station_name'] = station.get('name', station['id'])
            station_data['earthquake_time'] = earthquake_time / 1000.0
            
            station_results.append(station_data)
        
        # Выполняем триангуляцию для определения местоположения
        location_result = triangulation_solver.locate_earthquake(station_results)
        
        if location_result is None:
            return jsonify({
                'success': False,
                'error': 'Не удалось определить местоположение'
            }), 400
        
        return jsonify(_to_jsonable({
            'success': True,
            'event': {
                'id': event_id,
                'place': event_place,
                'country': event_country,
                'time': earthquake_time,
                'magnitude': magnitude,
                'depth': event_depth,
                'url': event_url,
                'updated': event_updated
            },
            'original_location': {
                'latitude': earthquake_lat,
                'longitude': earthquake_lon
            },
            'calculated_location': {
                'latitude': location_result['latitude'],
                'longitude': location_result['longitude'],
                'accuracy_km': location_result['accuracy_km']
            },
            'stations': station_results,
            'analysis': {
                'magnitude': magnitude,
                'stations_used': location_result['stations_used'],
                'accuracy_km': location_result['accuracy_km'],
                'meets_target_accuracy': bool(location_result['accuracy_km'] <= config.TARGET_ACCURACY_KM)
            }
        }))
    
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/realtime', methods=['GET'])
def get_realtime_data():
    """Получение данных в реальном времени"""
    try:
        center_lat = float(request.args.get('lat', 40.0))
        center_lon = float(request.args.get('lon', -120.0))
        hours = int(request.args.get('hours', 1))  # Последний час
        country = (request.args.get('country') or '').strip()
        max_magnitude_raw = request.args.get('max_mag', None)
        max_magnitude = None
        if max_magnitude_raw is not None and str(max_magnitude_raw).strip() != '':
            max_magnitude = float(max_magnitude_raw)
        scope = (request.args.get('scope') or 'region').strip().lower()
        if scope not in ('region', 'global'):
            scope = 'region'
        
        # Получаем недавние землетрясения
        if scope == 'global':
            earthquakes = api_client.get_recent_earthquakes(
                min_magnitude=config.MIN_MAGNITUDE,
                max_magnitude=max_magnitude,
                hours=hours
            )
        else:
            earthquakes = api_client.get_earthquakes_in_region(
                center_lat, center_lon,
                max_radius_km=config.MAX_RADIUS_KM,
                min_magnitude=config.MIN_MAGNITUDE,
                max_magnitude=max_magnitude,
                hours=hours
            )

        earthquakes = _filter_earthquakes_by_country(earthquakes, country)
        earthquakes = _filter_earthquakes_by_max_magnitude(earthquakes, max_magnitude)
        
        # Если есть землетрясения, анализируем самое последнее
        analysis_result = None
        if earthquakes:
            latest_eq = earthquakes[0]  # Уже отсортированы по времени
            analysis_result = analyze_earthquake_data(
                latest_eq['latitude'],
                latest_eq['longitude'],
                latest_eq['magnitude'],
                latest_eq['time'],
                event_meta=latest_eq
            )
        
        return jsonify(_to_jsonable({
            'success': True,
            'earthquakes': earthquakes,
            'latest_analysis': analysis_result,
            'timestamp': datetime.utcnow().isoformat()
        }))
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


def analyze_earthquake_data(lat, lon, magnitude, time_ms, event_meta=None):
    """Вспомогательная функция для анализа данных землетрясения"""
    try:
        stations = api_client.get_seismic_stations(lat, lon, config.MAX_RADIUS_KM)
        closest_stations = find_closest_stations(lat, lon, stations, count=3)
        
        if len(closest_stations) < 3:
            return None
        
        station_results = []
        for station in closest_stations:
            from app.utils import haversine_distance
            distance = haversine_distance(
                lat, lon,
                station['latitude'], station['longitude']
            )
            
            station_data = fourier_processor.process_station_data(
                station['id'],
                magnitude,
                distance,
                time_ms / 1000.0
            )
            
            station_data['latitude'] = station['latitude']
            station_data['longitude'] = station['longitude']
            station_data['station_name'] = station.get('name', station['id'])
            station_data['earthquake_time'] = time_ms / 1000.0
            
            station_results.append(station_data)
        
        location_result = triangulation_solver.locate_earthquake(station_results)
        
        if location_result:
            place = ''
            depth = None
            url = ''
            event_id = ''
            updated = None
            if isinstance(event_meta, dict):
                place = event_meta.get('place', '')
                depth = event_meta.get('depth', None)
                url = event_meta.get('url', '')
                event_id = event_meta.get('id', '')
                updated = event_meta.get('updated', None)

            country = _guess_country_from_place(place)

            return {
                'event': {
                    'id': event_id,
                    'place': place,
                    'country': country,
                    'time': time_ms,
                    'magnitude': magnitude,
                    'depth': depth,
                    'url': url,
                    'updated': updated
                },
                'calculated_location': {
                    'latitude': location_result['latitude'],
                    'longitude': location_result['longitude'],
                    'accuracy_km': location_result['accuracy_km']
                },
                'stations': station_results
            }
        
        return None
    
    except Exception as e:
        print(f"Ошибка при анализе: {e}")
        return None


if __name__ == '__main__':
    # Создаем директорию для данных если её нет
    os.makedirs(config.DATA_DIR, exist_ok=True)
    
    app.run(
        host=config.FLASK_HOST,
        port=config.FLASK_PORT,
        debug=config.FLASK_DEBUG
    )

