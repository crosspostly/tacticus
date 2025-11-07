# Tacticus Smart Automation

Automate routine missions in Warhammer 40K Tacticus using local AI.

## Installation

1. Create virtual environment:
```bash
python3 -m venv venv
source venv/bin/activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

## Usage

1. Run the Flask server:
```bash
source venv/bin/activate
python app.py
```

2. Open browser and navigate to:
```
http://localhost:5000
```

3. Enter your Tacticus API token in the Setup tab
4. Configure automation goals and start

## Requirements

- Python 3.8+
- Ollama running on localhost:11434 with mistral model
- Tacticus game running in fullscreen mode
- Proper screen coordinates configured (see BUTTON_COORDINATES in app.py)

## Features

- Automated mission completion
- AI-powered decision making
- Real-time screen monitoring
- Statistics and logging
- Web-based dashboard