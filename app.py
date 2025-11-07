# ============================================================================
# TACTICUS SMART AUTOMATION - ПОЛНЫЙ app.py
# Версия: 1.0
# Требует: Flask 2.3, requests, pillow, mss, pyautogui
# ============================================================================

from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
import time, json, base64, pyautogui, mss, requests, io, threading, os, logging
from PIL import Image, ImageDraw
from datetime import datetime
from typing import Dict, List, Optional, Tuple
import traceback

# ============================================================================
# СЕКЦИЯ 1: ИНИЦИАЛИЗАЦИЯ И ЛОГИРОВАНИЕ
# ============================================================================

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('automation.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

# ============================================================================
# СЕКЦИЯ 2: КОНФИГУРАЦИЯ
# ============================================================================

OLLAMA_URL = "http://localhost:11434/v1/chat/completions"
OLLAMA_TIMEOUT = 30
RETRY_ATTEMPTS = 3
RETRY_DELAY = 2

TACTICUS_API_URL = "https://api.tacticusgame.com"
TACTICUS_API_TOKEN = ""

# Глобальное состояние
AUTO_RUNNING = False
CURRENT_GOAL = ""
CURRENT_MISSION_PLAN = None
CACHED_CHARACTERS = {}
CACHED_MISSIONS = {}
CURRENT_ENERGY = 0
MAX_ENERGY = 50

# Позиции кнопок НА ЭКРАНЕ (НУЖНО КАЛИБРОВАТЬ!)
# Для разрешения 1920x1080 - используйте эти координаты как шаблон
# Для другого разрешения - используйте калькулятор: x = width * 0.5, y = height * 0.83
BUTTON_COORDINATES = {
    "attack": (960, 900),        # Центр экрана, нижняя часть
    "defend": (700, 900),         # Левее центра, нижняя часть
    "heal": (1200, 900),          # Правее центра, нижняя часть
    "collect": (960, 1080),       # Центр экрана, самый низ
    "confirm": (960, 1000),       # Центр экрана, чуть выше
}

# ============================================================================
# СЕКЦИЯ 3: AutomationLogger КЛАСС
# ============================================================================

class AutomationLogger:
    """Логирование всех событий автоматизации"""
    
    def __init__(self):
        self.events = []
        self.stats = {
            "missions_completed": 0,
            "shards_earned": 0,
            "energy_used": 0,
            "errors": 0,
            "start_time": None,
            "end_time": None
        }
    
    def log(self, event_type: str, data: dict, level: str = "INFO"):
        """Логировать событие"""
        event = {
            "timestamp": datetime.now().isoformat(),
            "type": event_type,
            "data": data,
            "level": level
        }
        self.events.append(event)
        
        log_func = getattr(logger, level.lower(), logger.info)
        log_func(f"[{event_type}] {data}")
    
    def get_logs(self, limit: int = 100, level_filter: str = None) -> List[dict]:
        """Получить логи"""
        logs = self.events[-limit:]
        if level_filter:
            logs = [l for l in logs if l["level"] == level_filter]
        return logs
    
    def export_stats(self) -> dict:
        """Экспортировать статистику"""
        stats_copy = self.stats.copy()
        if stats_copy["start_time"]:
            duration = (stats_copy["end_time"] or datetime.now()) - stats_copy["start_time"]
            stats_copy["duration_seconds"] = duration.total_seconds()
        return stats_copy

automation_log = AutomationLogger()

# ============================================================================
# СЕКЦИЯ 4: API ФУНКЦИИ
# ============================================================================

def make_api_request(method: str, endpoint: str, data: dict = None, retries: int = RETRY_ATTEMPTS) -> Optional[dict]:
    """Универсальный API запрос с retry логикой"""
    url = f"{TACTICUS_API_URL}{endpoint}"
    headers = {
        "Authorization": f"Bearer {TACTICUS_API_TOKEN}",
        "Content-Type": "application/json"
    }
    
    for attempt in range(retries):
        try:
            if method == "GET":
                response = requests.get(url, headers=headers, timeout=10)
            elif method == "POST":
                response = requests.post(url, headers=headers, json=data, timeout=10)
            else:
                raise ValueError(f"Unsupported method: {method}")
            
            response.raise_for_status()
            result = response.json()
            
            automation_log.log("api_request_success", {
                "method": method,
                "endpoint": endpoint,
                "attempt": attempt + 1
            }, "DEBUG")
            
            return result
        
        except requests.exceptions.Timeout:
            automation_log.log("api_timeout", {
                "endpoint": endpoint,
                "attempt": attempt + 1
            }, "WARNING")
            if attempt < retries - 1:
                time.sleep(RETRY_DELAY)
        
        except Exception as e:
            automation_log.log("api_error", {
                "endpoint": endpoint,
                "error": str(e)
            }, "ERROR")
            if attempt < retries - 1:
                time.sleep(RETRY_DELAY)
    
    return None

def get_characters_from_api() -> Dict[str, dict]:
    """Получить персонажей"""
    global CACHED_CHARACTERS
    
    if not TACTICUS_API_TOKEN:
        return {}
    
    result = make_api_request("GET", "/players/me/characters")
    
    if result:
        CACHED_CHARACTERS = {}
        chars = result if isinstance(result, list) else result.get('characters', [])
        
        for char in chars:
            CACHED_CHARACTERS[char['name']] = {
                'level': char.get('level', 0),
                'rank': char.get('rank', 'N/A'),
                'stars': char.get('stars', 0),
                'shards': char.get('shards', 0),
                'faction': char.get('faction', 'Unknown'),
                'summoner_for': char.get('summoner_for', [])
            }
        
        automation_log.log("characters_loaded", {
            "count": len(CACHED_CHARACTERS)
        })
    
    return CACHED_CHARACTERS

def get_missions_from_api() -> Dict[str, dict]:
    """Получить миссии"""
    global CACHED_MISSIONS
    
    if not TACTICUS_API_TOKEN:
        return {}
    
    result = make_api_request("GET", "/missions")
    
    if result:
        CACHED_MISSIONS = {}
        missions = result if isinstance(result, list) else result.get('missions', [])
        
        for m in missions:
            CACHED_MISSIONS[m['id']] = {
                'name': m.get('name', 'Unknown'),
                'type': m.get('type', 'campaign'),
                'energy': m.get('energy_cost', 0),
                'reward_shards': m.get('rewards', {}).get('character'),
                'reward_amount': m.get('rewards', {}).get('amount', 0),
                'requirement': m.get('requirements', {}).get('special_rule', 'none')
            }
        
        automation_log.log("missions_loaded", {
            "count": len(CACHED_MISSIONS)
        })
    
    return CACHED_MISSIONS

def get_player_status() -> dict:
    """Получить энергию и статус"""
    result = make_api_request("GET", "/players/me/status")
    
    if result:
        return {
            "energy": result.get('energy', 0),
            "max_energy": result.get('max_energy', 50),
            "level": result.get('level', 1)
        }
    
    return {"energy": 0, "max_energy": 50, "level": 1}

# ============================================================================
# СЕКЦИЯ 5: SCREEN CAPTURE ФУНКЦИИ
# ============================================================================

def take_screenshot() -> Image.Image:
    """Снять скриншот"""
    try:
        with mss.mss() as sct:
            monitor = sct.monitors[1]
            screenshot = sct.grab(monitor)
            image = Image.frombytes('RGB', screenshot.size, screenshot.rgb)
            return image
    except Exception as e:
        automation_log.log("screenshot_error", {"error": str(e)}, "ERROR")
        raise

def image_to_base64(image: Image.Image) -> str:
    """Конвертировать в Base64"""
    try:
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        buffer.seek(0)
        return base64.b64encode(buffer.getvalue()).decode('utf-8')
    except Exception as e:
        automation_log.log("base64_error", {"error": str(e)}, "ERROR")
        return ""

def click_button(button_name: str, offset: Tuple[int, int] = (0, 0)):
    """Кликнуть по кнопке"""
    try:
        x, y = BUTTON_COORDINATES.get(button_name, (960, 900))
        x += offset[0]
        y += offset[1]
        
        pyautogui.click(x, y)
        automation_log.log("click_executed", {
            "button": button_name,
            "coordinates": (x, y)
        }, "DEBUG")
        
        time.sleep(0.5)  # Подождать анимацию
    except Exception as e:
        automation_log.log("click_error", {
            "button": button_name,
            "error": str(e)
        }, "ERROR")

# ============================================================================
# СЕКЦИЯ 6: AI АНАЛИЗ
# ============================================================================

def ask_ollama(image: Image.Image, question: str, context: str = "") -> str:
    """Спросить Ollama ИИ"""
    try:
        img_base64 = image_to_base64(image)
        if not img_base64:
            return ""
        
        full_question = f"{context}\n\n{question}" if context else question
        
        payload = {
            "model": "mistral",
            "messages": [{
                "role": "user",
                "content": f"[image]\n\n{full_question}"
            }],
            "temperature": 0.3,
            "max_tokens": 150
        }
        
        response = requests.post(OLLAMA_URL, json=payload, timeout=OLLAMA_TIMEOUT)
        response.raise_for_status()
        result = response.json()
        answer = result['choices'][0]['message']['content'].strip()
        
        automation_log.log("ollama_response", {
            "question": question[:50],
            "answer": answer[:50]
        }, "DEBUG")
        
        return answer
    except Exception as e:
        automation_log.log("ollama_error", {"error": str(e)}, "ERROR")
        return ""

def analyze_mission_requirements(screenshot: Image.Image) -> dict:
    """Анализировать требования миссии"""
    try:
        response = ask_ollama(screenshot, """
        Analyze this Tacticus mission screen.
        Return ONLY JSON with NO other text:
        {
            "requirements": "defeat_necrons" | "imperium_only" | "none",
            "difficulty": "easy" | "normal" | "hard",
            "estimated_energy": <number>
        }
        """)
        
        if response.startswith("{"):
            return json.loads(response)
        
        return {
            "requirements": "none",
            "difficulty": "normal",
            "estimated_energy": 3
        }
    except Exception as e:
        automation_log.log("analysis_error", {"error": str(e)}, "ERROR")
        return {"requirements": "none", "difficulty": "normal", "estimated_energy": 3}

def select_best_team(mission_requirements: dict, available_characters: Dict) -> List[str]:
    """Выбрать лучшую команду"""
    try:
        team = []
        requirements = mission_requirements.get("requirements", "")
        
        # Сортировать по уровню
        sorted_chars = sorted(
            available_characters.items(),
            key=lambda x: x[1].get('level', 0),
            reverse=True
        )
        
        # Если требование Necron
        if "necron" in requirements.lower():
            necron_chars = [
                name for name, data in sorted_chars
                if "Necron" in name or data.get('faction', '').lower() == 'necron'
            ]
            team = necron_chars[:3]
        
        # Если требование Imperium
        elif "imperium" in requirements.lower():
            imperium_chars = [
                name for name, data in sorted_chars
                if "Imperium" not in name and data.get('faction', '').lower() == 'imperium'
            ]
            team = imperium_chars[:3]
        
        # Если нет требований - берём сильнейших + саммонеров
        else:
            for char_name, char_data in sorted_chars:
                if len(team) >= 3:
                    break
                team.append(char_name)
        
        # Заполнить если мало
        while len(team) < 3 and sorted_chars:
            if sorted_chars[0][0] not in team:
                team.append(sorted_chars[0][0])
            sorted_chars = sorted_chars[1:]
        
        automation_log.log("team_selected", {
            "team": team,
            "requirement": requirements
        })
        
        return team[:3]
    except Exception as e:
        automation_log.log("team_error", {"error": str(e)}, "ERROR")
        return list(available_characters.keys())[:3]

# ============================================================================
# СЕКЦИЯ 7: BATTLE LOGIC
# ============================================================================

class BattleSession:
    """Сессия боя"""
    def __init__(self, mission: dict, team: List[str], strategy: str):
        self.mission = mission
        self.team = team
        self.strategy = strategy
        self.round = 0
        self.start_time = datetime.now()
    
    def get_context(self) -> str:
        """Получить контекст для ИИ"""
        return f"""
BATTLE CONTEXT:
- Mission: {self.mission.get('name', 'Unknown')}
- Team: {', '.join(self.team)}
- Strategy: {self.strategy}
- Round: {self.round}
        """

def handle_battle(mission: dict, team: List[str]) -> bool:
    """Выполнить один бой"""
    try:
        automation_log.log("battle_start", {
            "mission": mission.get('name'),
            "team": team
        })
        
        # Анализировать требования один раз
        screenshot = take_screenshot()
        mission_analysis = analyze_mission_requirements(screenshot)
        
        # Создать стратегию один раз
        strategy_prompt = f"""
Based on mission: {mission.get('name')}
Requirements: {mission_analysis}
Team: {team}

What is the STRATEGY? (2-3 sentences max)
        """
        strategy = ask_ollama(screenshot, strategy_prompt)
        session = BattleSession(mission, team, strategy)
        
        automation_log.log("battle_strategy_set", {"strategy": strategy})
        
        # Основной цикл боя
        max_rounds = 20
        battle_won = False
        
        for round_num in range(max_rounds):
            session.round = round_num
            screenshot = take_screenshot()
            
            # Спросить ИИ что делать
            action_prompt = f"""
{session.get_context()}

Current screen is shown as image.
What action THIS ROUND ONLY?
Answer with ONE word:
- ATTACK
- DEFEND
- HEAL
- COLLECT (if battle won)
- RETREAT
            """
            
            action = ask_ollama(screenshot, action_prompt).strip().upper()
            
            automation_log.log("battle_action", {
                "round": round_num,
                "action": action
            }, "DEBUG")
            
            # Выполнить действие
            if action == "ATTACK":
                click_button("attack")
            elif action == "DEFEND":
                click_button("defend")
            elif action == "HEAL":
                click_button("heal")
            elif action == "COLLECT":
                click_button("collect")
                battle_won = True
                break
            elif action == "RETREAT":
                break
            
            time.sleep(2)
        
        if battle_won:
            automation_log.log("battle_won", {
                "mission": mission.get('name'),
                "rounds": session.round,
                "reward": f"{mission.get('reward_amount')} {mission.get('reward_shards')} shards"
            })
            
            automation_log.stats["missions_completed"] += 1
            automation_log.stats["shards_earned"] += mission.get('reward_amount', 0)
            
            return True
        else:
            automation_log.log("battle_lost", {
                "mission": mission.get('name')
            }, "WARNING")
            return False
    
    except Exception as e:
        automation_log.log("battle_error", {
            "error": str(e),
            "traceback": traceback.format_exc()
        }, "ERROR")
        automation_log.stats["errors"] += 1
        return False

# ============================================================================
# СЕКЦИЯ 8: ОСНОВНОЙ ЦИКЛ
# ============================================================================

def auto_battle_loop():
    """Основной цикл автоматизации"""
    global AUTO_RUNNING, CURRENT_GOAL, CURRENT_ENERGY
    
    try:
        automation_log.stats["start_time"] = datetime.now()
        automation_log.log("automation_started", {"goal": CURRENT_GOAL})
        
        # Получить энергию
        status = get_player_status()
        CURRENT_ENERGY = status.get("energy", 0)
        
        iteration = 0
        
        while AUTO_RUNNING:
            iteration += 1
            
            # Проверить энергию
            if CURRENT_ENERGY <= 0:
                automation_log.log("out_of_energy", {"total_iterations": iteration})
                break
            
            # Выбрать миссию (пока просто первая)
            if not CACHED_MISSIONS:
                break
            
            mission = list(CACHED_MISSIONS.values())[0]
            
            # Выбрать команду
            team = select_best_team({}, CACHED_CHARACTERS)
            
            if not team:
                break
            
            # Выполнить бой
            success = handle_battle(mission, team)
            
            if success:
                CURRENT_ENERGY -= mission.get('energy', 0)
                automation_log.stats["energy_used"] += mission.get('energy', 0)
            
            time.sleep(1)
        
        automation_log.stats["end_time"] = datetime.now()
        automation_log.log("automation_finished", {
            "stats": automation_log.export_stats()
        })
    
    except Exception as e:
        automation_log.log("automation_error", {
            "error": str(e),
            "traceback": traceback.format_exc()
        }, "ERROR")
    
    finally:
        AUTO_RUNNING = False

# ============================================================================
# СЕКЦИЯ 9: FLASK МАРШРУТЫ
# ============================================================================

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/set-api-token', methods=['POST'])
def set_api_token():
    global TACTICUS_API_TOKEN
    
    try:
        data = request.json
        token = data.get('token', '').strip()
        
        if not token:
            return jsonify({"status": "error", "message": "No token"}), 400
        
        TACTICUS_API_TOKEN = token
        
        characters = get_characters_from_api()
        missions = get_missions_from_api()
        
        if not characters:
            return jsonify({"status": "error", "message": "Invalid token"}), 401
        
        return jsonify({
            "status": "ok",
            "characters": characters,
            "character_count": len(characters),
            "missions": missions,
            "mission_count": len(missions)
        })
    
    except Exception as e:
        automation_log.log("token_error", {"error": str(e)}, "ERROR")
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/screenshot', methods=['GET'])
def screenshot():
    try:
        img = take_screenshot()
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        buffer.seek(0)
        img_base64 = base64.b64encode(buffer.getvalue()).decode()
        
        return jsonify({'image': f'data:image/png;base64,{img_base64}'})
    except Exception as e:
        automation_log.log("screenshot_route_error", {"error": str(e)}, "ERROR")
        return jsonify({"status": "error"}), 500

@app.route('/api/characters', methods=['GET'])
def get_characters():
    if not CACHED_CHARACTERS:
        return jsonify({"status": "error"}), 401
    return jsonify(CACHED_CHARACTERS)

@app.route('/api/missions', methods=['GET'])
def get_missions():
    if not CACHED_MISSIONS:
        return jsonify({"status": "error"}), 401
    return jsonify(CACHED_MISSIONS)

@app.route('/api/start', methods=['POST'])
def start_auto():
    global AUTO_RUNNING, CURRENT_GOAL
    
    try:
        data = request.json
        goal = data.get('goal', '')
        
        if not goal or not CACHED_CHARACTERS:
            return jsonify({"status": "error"}), 400
        
        CURRENT_GOAL = goal
        
        if not AUTO_RUNNING:
            AUTO_RUNNING = True
            thread = threading.Thread(target=auto_battle_loop)
            thread.daemon = True
            thread.start()
            
            return jsonify({"status": "started", "goal": CURRENT_GOAL})
        
        return jsonify({"status": "already_running"})
    
    except Exception as e:
        automation_log.log("start_error", {"error": str(e)}, "ERROR")
        return jsonify({"status": "error"}), 500

@app.route('/api/stop', methods=['POST'])
def stop_auto():
    global AUTO_RUNNING
    AUTO_RUNNING = False
    automation_log.log("stopped_by_user", {})
    return jsonify({"status": "stopped"})

@app.route('/api/status', methods=['GET'])
def status():
    return jsonify({
        "running": AUTO_RUNNING,
        "goal": CURRENT_GOAL,
        "token_set": len(TACTICUS_API_TOKEN) > 0,
        "characters_loaded": len(CACHED_CHARACTERS),
        "missions_loaded": len(CACHED_MISSIONS),
        "energy": CURRENT_ENERGY,
        "max_energy": MAX_ENERGY
    })

@app.route('/api/logs', methods=['GET'])
def get_logs():
    limit = request.args.get('limit', 100, type=int)
    level = request.args.get('level', None, type=str)
    
    logs = automation_log.get_logs(limit=limit, level_filter=level)
    
    return jsonify({
        "logs": logs,
        "stats": automation_log.export_stats(),
        "total_events": len(automation_log.events)
    })

@app.route('/api/logs/download', methods=['GET'])
def download_logs():
    """Скачать логи как текст"""
    log_content = "\n".join([
        f"{log['timestamp']} [{log['level']}] {log['type']}: {log['data']}"
        for log in automation_log.events
    ])
    return log_content, 200, {"Content-Type": "text/plain"}

# ============================================================================
# ГЛАВНЫЙ БЛОК
# ============================================================================

if __name__ == '__main__':
    print("🌐 Server starting on http://localhost:5000")
    print("📋 Logs: /api/logs")
    print("💾 Download logs: /api/logs/download")
    
    app.run(debug=True, port=5000)