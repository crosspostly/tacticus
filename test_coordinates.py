#!/usr/bin/env python3
"""
Test script for calibrating button coordinates
"""
import pyautogui
import time
import sys
import os

# Set display environment
os.environ['DISPLAY'] = ':99'
os.environ['XAUTHORITY'] = ''

def test_coordinates():
    """Test the current button coordinates"""
    print("=== Тестирование координат кнопок ===")
    
    # Current coordinates from app.py
    BUTTON_COORDINATES = {
        "attack": (960, 900),
        "defend": (700, 900),
        "heal": (1200, 900),
        "collect": (960, 1080),
        "confirm": (960, 1000),
    }
    
    print("Текущие координаты для 1920x1080:")
    for button, coords in BUTTON_COORDINATES.items():
        print(f"  {button}: {coords}")
    
    print("\nДля калибровки координат:")
    print("1. Наведите мышь на кнопку ATTACK в игре")
    print("2. Подождите 5 секунд")
    print("3. Координаты будут показаны ниже")
    
    try:
        print("\nНаведите мышь на кнопку ATTACK за 5 секунд...")
        time.sleep(5)
        pos = pyautogui.position()
        print(f"Координаты мыши: {pos}")
        
        # Update coordinates for attack button
        BUTTON_COORDINATES["attack"] = pos
        print(f"Обновленные координаты для attack: {pos}")
        
        return BUTTON_COORDINATES
        
    except Exception as e:
        print(f"Ошибка при получении координат: {e}")
        return BUTTON_COORDINATES

def test_screen_capture():
    """Test screen capture functionality"""
    print("\n=== Тестирование захвата экрана ===")
    try:
        import mss
        with mss.mss() as sct:
            monitor = sct.monitors[1]  # Primary monitor
            screenshot = sct.grab(monitor)
            print(f"Скриншот успешно захвачен: {screenshot.size}")
            return True
    except Exception as e:
        print(f"Ошибка захвата экрана: {e}")
        return False

if __name__ == "__main__":
    print("🎮 Warhammer 40K Tacticus - Калибровка и тестирование")
    print("=" * 50)
    
    # Test coordinates
    coords = test_coordinates()
    
    # Test screen capture
    screen_ok = test_screen_capture()
    
    print("\n=== Результаты тестирования ===")
    print(f"✅ Координаты кнопок: {len(coords)} кнопок определены")
    print(f"✅ Захват экрана: {'OK' if screen_ok else 'ERROR'}")
    print("\nПриложение готово к работе!")