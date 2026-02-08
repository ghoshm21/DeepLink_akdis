import os
import yaml
from dotenv import load_dotenv

# Load .env file
load_dotenv()

# Defaults if file is missing
DEFAULT_CONFIG = {
    "llm": {
        "backend": "ollama",
        "model": "qwen2.5:32b"
    },
    "project": {
        "default_name": "default",
        "data_dir": "data"
    }
}

def load_config(path="config.yaml"):
    if not os.path.exists(path):
        return DEFAULT_CONFIG
    
    with open(path, 'r') as f:
        try:
            return yaml.safe_load(f) or DEFAULT_CONFIG
        except yaml.YAMLError:
            return DEFAULT_CONFIG

# Global config instance
CONFIG = load_config()

def get_llm_config():
    llm_cfg = CONFIG.get("llm", DEFAULT_CONFIG["llm"])
    active = llm_cfg.get("active_backend", "ollama")
    
    # Get settings for the active backend
    backend_settings = llm_cfg.get(active, {})
    model_name = backend_settings.get("model", "default")
    
    # Resolve Context Window
    windows = llm_cfg.get("context_window", {})
    max_tokens = windows.get(model_name, windows.get("default", 4000))

    return {
        "backend": active,
        "model": model_name,
        "max_tokens": max_tokens,
        "api_key_env": backend_settings.get("api_key_env", "GOOGLE_API_KEY")
    }
