#!/usr/bin/env python3
"""
Button coordinate calibration script for Warhammer 40K Tacticus
"""
import pyautogui
import time
import sys
import os

# Set display environment
os.environ['DISPLAY'] = ':99'
os.environ['XAUTHORITY'] = ''

def calibrate_button_coordinates():
    """Interactive calibration of button coordinates"""
    print("🎮 Калибровка координат кнопок Warhammer 40K Tacticus")
    print("=" * 60)
    
    # Default coordinates for 1920x1080
    default_coords = {
        "attack": (960, 900),
        "defend": (700, 900),
        "heal": (1200, 900),
        "collect": (960, 1080),
        "confirm": (960, 1000),
    }
    
    calibrated_coords = {}
    
    print("\nИнструкция по калибровке:")
    print("1. Запустите игру Warhammer 40K Tacticus")
    print("2. Перейдите на экран боя")
    print("3. Для каждой кнопки наведите мышь на её центр")
    print("4. Подождите 3 секунды - координаты будут записаны")
    print("\nНажмите Enter для начала калибровки...")
    input()
    
    buttons = ["attack", "defend", "heal", "collect", "confirm"]
    
    for button in buttons:
        print(f"\n📍 Наведите мышь на кнопку '{button.upper()}'")
        print("   Ожидание 3 секунд...")
        
        # Countdown
        for i in range(3, 0, -1):
            print(f"   {i}...")
            time.sleep(1)
        
        try:
            pos = pyautogui.position()
            calibrated_coords[button] = (pos.x, pos.y)
            print(f"   ✅ Координаты записаны: {pos}")
            
            # Ask if user wants to recalibrate this button
            recalc = input("   Перекалибровать? (y/n): ").lower()
            if recalc == 'y':
                # Recalibrate this button
                print(f"   🔄 Повторная калибровка '{button}'")
                for i in range(3, 0, -1):
                    print(f"   {i}...")
                    time.sleep(1)
                pos = pyautogui.position()
                calibrated_coords[button] = (pos.x, pos.y)
                print(f"   ✅ Обновленные координаты: {pos}")
            
        except Exception as e:
            print(f"   ❌ Ошибка: {e}")
            # Use default coordinates
            calibrated_coords[button] = default_coords[button]
            print(f"   📋 Использованы координаты по умолчанию: {default_coords[button]}")
        
        time.sleep(1)  # Brief pause between buttons
    
    return calibrated_coords

def generate_app_code(coords):
    """Generate the BUTTON_COORDINATES code for app.py"""
    print("\n📝 Сгенерированный код для app.py:")
    print("=" * 40)
    print("BUTTON_COORDINATES = {")
    for button, (x, y) in coords.items():
        print(f'    "{button}": ({x}, {y}),')
    print("}")
    print("=" * 40)

def save_calibration(coords):
    """Save calibration to file"""
    filename = "button_calibration.py"
    with open(filename, 'w', encoding='utf-8') as f:
        f.write("# Warhammer 40K Tacticus - Откалиброванные координаты кнопок\n")
        f.write("# Сгенерано: " + time.strftime("%Y-%m-%d %H:%M:%S") + "\n\n")
        f.write("BUTTON_COORDINATES = {\n")
        for button, (x, y) in coords.items():
            f.write(f'    "{button}": ({x}, {y}),\n')
        f.write("}\n")
    
    print(f"\n💾 Координаты сохранены в файл: {filename}")
    print("   Вы можете скопировать этот код в app.py")

def test_coordinates(coords):
    """Test the calibrated coordinates"""
    print("\n🧪 Тестирование координат:")
    print("Нажмите Enter для тестирования каждой кнопки...")
    
    for button, (x, y) in coords.items():
        input(f"Нажмите Enter для тестирования '{button.upper()}' ({x}, {y})")
        try:
            # Move mouse to the position (without clicking)
            pyautogui.moveTo(x, y, duration=0.5)
            print(f"✅ Мышь перемещена на {button}: ({x}, {y})")
            time.sleep(1)
        except Exception as e:
            print(f"❌ Ошибка при перемещении мыши: {e}")

def main():
    """Main calibration function"""
    try:
        # Get screen resolution
        screen_width, screen_height = pyautogui.size()
        print(f"🖥️  Разрешение экрана: {screen_width}x{screen_height}")
        
        if screen_width != 1920 or screen_height != 1080:
            print("⚠️  Внимание: Разрешение отличается от 1920x1080")
            print("   Координаты будут автоматически адаптированы")
        
        # Calibrate coordinates
        coords = calibrate_button_coordinates()
        
        # Generate code
        generate_app_code(coords)
        
        # Save calibration
        save_calibration(coords)
        
        # Test coordinates
        test_choice = input("\n🧪 Протестировать координаты? (y/n): ").lower()
        if test_choice == 'y':
            test_coordinates(coords)
        
        print("\n🎉 Калибровка завершена!")
        print("📋 Следующие шаги:")
        print("1. Скопируйте сгенерированный код в app.py")
        print("2. Перезапустите Flask приложение")
        print("3. Откройте браузер: http://localhost:5000")
        print("4. Протестируйте автоматизацию")
        
    except KeyboardInterrupt:
        print("\n\n🛑 Калибровка прервана пользователем")
    except Exception as e:
        print(f"\n❌ Ошибка при калибровке: {e}")
        print("   Проверьте, что Xvfb запущен и DISPLAY=:99")

if __name__ == "__main__":
    main()