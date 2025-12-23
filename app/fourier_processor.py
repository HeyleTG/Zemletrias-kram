"""
Обработка сейсмических данных с использованием преобразования Фурье
"""
import numpy as np
from scipy import signal
from scipy.fft import fft, fftfreq
from typing import Dict, List, Tuple
import sys
import os

# Добавляем родительскую директорию в путь для импорта config
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config


class FourierProcessor:
    """Класс для обработки сейсмических данных через FFT"""
    
    def __init__(self, sample_rate: float = None, window_size: int = None):
        """
        Инициализация процессора
        
        Args:
            sample_rate: Частота дискретизации (Гц)
            window_size: Размер окна для FFT
        """
        self.sample_rate = sample_rate or config.SAMPLE_RATE
        self.window_size = window_size or config.WINDOW_SIZE
    
    def generate_seismic_signal(self, 
                                magnitude: float,
                                distance: float,
                                duration: float = 10.0) -> np.ndarray:
        """
        Генерирует симулированный сейсмический сигнал
        
        В реальном проекте здесь были бы реальные данные с датчиков
        
        Args:
            magnitude: Магнитуда землетрясения
            distance: Расстояние от эпицентра до датчика (км)
            duration: Длительность сигнала (секунды)
        
        Returns:
            Массив значений сигнала
        """
        t = np.linspace(0, duration, int(self.sample_rate * duration))
        
        # Амплитуда зависит от магнитуды и расстояния
        base_amplitude = magnitude * 0.1
        distance_factor = 1.0 / (1.0 + distance / 100.0)
        amplitude = base_amplitude * distance_factor
        
        # Основная частота сейсмического сигнала (обычно 0.1-10 Гц)
        primary_freq = 1.0 + magnitude * 0.5
        
        # Создаем сложный сигнал с несколькими гармониками
        signal_data = (
            amplitude * np.sin(2 * np.pi * primary_freq * t) +
            0.3 * amplitude * np.sin(2 * np.pi * primary_freq * 2 * t) +
            0.1 * amplitude * np.sin(2 * np.pi * primary_freq * 3 * t)
        )
        
        # Добавляем затухание
        decay = np.exp(-t / (duration * 0.3))
        signal_data *= decay
        
        # Добавляем шум
        noise = np.random.normal(0, amplitude * 0.1, len(t))
        signal_data += noise
        
        return signal_data
    
    def apply_fft(self, signal_data: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        Применяет быстрое преобразование Фурье к сигналу
        
        Args:
            signal_data: Входной сигнал
        
        Returns:
            Кортеж (частоты, амплитуды)
        """
        # Применяем окно Ханна для уменьшения утечки спектра
        windowed = signal_data * np.hanning(len(signal_data))
        
        # Выполняем FFT
        fft_values = fft(windowed)
        fft_magnitude = np.abs(fft_values)
        
        # Вычисляем частоты
        frequencies = fftfreq(len(signal_data), 1.0 / self.sample_rate)
        
        # Берем только положительные частоты
        positive_freq_idx = frequencies >= 0
        frequencies = frequencies[positive_freq_idx]
        fft_magnitude = fft_magnitude[positive_freq_idx]
        
        return frequencies, fft_magnitude
    
    def find_dominant_frequencies(self, 
                                  frequencies: np.ndarray,
                                  magnitudes: np.ndarray,
                                  top_n: int = 5) -> List[Dict]:
        """
        Находит доминирующие частоты в спектре
        
        Args:
            frequencies: Массив частот
            magnitudes: Массив амплитуд
            top_n: Количество топ частот
        
        Returns:
            Список словарей с информацией о частотах
        """
        # Находим пики в спектре
        peaks, properties = signal.find_peaks(
            magnitudes,
            height=np.max(magnitudes) * 0.1,  # Минимальная высота пика
            distance=len(magnitudes) // 20  # Минимальное расстояние между пиками
        )
        
        # Сортируем пики по амплитуде
        peak_data = []
        for peak_idx in peaks:
            peak_data.append({
                'frequency': float(frequencies[peak_idx]),
                'magnitude': float(magnitudes[peak_idx]),
                'index': int(peak_idx)
            })
        
        peak_data.sort(key=lambda x: x['magnitude'], reverse=True)
        
        return peak_data[:top_n]
    
    def calculate_time_delay(self,
                            signal1: np.ndarray,
                            signal2: np.ndarray) -> float:
        """
        Вычисляет временную задержку между двумя сигналами
        используя кросс-корреляцию
        
        Args:
            signal1, signal2: Два сигнала для сравнения
        
        Returns:
            Задержка в секундах
        """
        # Нормализуем сигналы
        signal1_norm = (signal1 - np.mean(signal1)) / np.std(signal1)
        signal2_norm = (signal2 - np.mean(signal2)) / np.std(signal2)
        
        # Вычисляем кросс-корреляцию
        correlation = np.correlate(signal1_norm, signal2_norm, mode='full')
        
        # Находим индекс максимальной корреляции
        max_corr_idx = np.argmax(correlation)
        
        # Вычисляем задержку
        # Центр корреляции находится в len(signal1) - 1
        center_idx = len(signal1) - 1
        delay_samples = max_corr_idx - center_idx
        delay_seconds = delay_samples / self.sample_rate
        
        return delay_seconds
    
    def process_station_data(self,
                            station_id: str,
                            magnitude: float,
                            distance: float,
                            earthquake_time: float) -> Dict:
        """
        Обрабатывает данные с одной станции
        
        Args:
            station_id: ID станции
            magnitude: Магнитуда землетрясения
            distance: Расстояние до эпицентра
            earthquake_time: Время землетрясения
        
        Returns:
            Словарь с результатами обработки
        """
        # Генерируем сигнал
        signal_data = self.generate_seismic_signal(magnitude, distance)
        
        # Применяем FFT
        frequencies, fft_magnitude = self.apply_fft(signal_data)
        
        # Находим доминирующие частоты
        dominant_freqs = self.find_dominant_frequencies(frequencies, fft_magnitude)
        
        # Вычисляем общую энергию сигнала
        total_energy = np.sum(fft_magnitude ** 2)
        
        # Вычисляем время прибытия волны (P-волна)
        # В реальности это определяется по началу сигнала
        arrival_time = earthquake_time + (distance / 6.0)  # Скорость P-волны ~6 км/с
        
        return {
            'station_id': station_id,
            'signal': signal_data.tolist(),
            'frequencies': frequencies.tolist(),
            'fft_magnitude': fft_magnitude.tolist(),
            'dominant_frequencies': dominant_freqs,
            'total_energy': float(total_energy),
            'arrival_time': arrival_time,
            'distance': distance,
            'magnitude': magnitude
        }

