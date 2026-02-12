
import json
import os
import uuid
from typing import List, Dict, Any, Optional
from pydantic import BaseModel

CONFIG_FILE = "config/saved_filters.json"

class SavedFilter(BaseModel):
    id: str
    name: str
    payload: Dict[str, Any]

class SavedFilterService:
    def _load_config(self) -> Dict[str, List[Dict]]:
        if not os.path.exists(CONFIG_FILE):
            return {}
        try:
            with open(CONFIG_FILE, 'r') as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_config(self, config: Dict[str, List[Dict]]):
        os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
        with open(CONFIG_FILE, 'w') as f:
            json.dump(config, f, indent=2)

    def get_filters(self, dashboard: str) -> List[SavedFilter]:
        config = self._load_config()
        raw_list = config.get(dashboard, [])
        return [SavedFilter(**item) for item in raw_list]

    def save_filter(self, dashboard: str, name: str, payload: Dict[str, Any]) -> SavedFilter:
        config = self._load_config()
        if dashboard not in config:
            config[dashboard] = []
        
        new_filter = {
            "id": str(uuid.uuid4()),
            "name": name,
            "payload": payload
        }
        config[dashboard].append(new_filter)
        self._save_config(config)
        return SavedFilter(**new_filter)

    def delete_filter(self, dashboard: str, filter_id: str) -> bool:
        config = self._load_config()
        if dashboard not in config:
            return False
        
        original_len = len(config[dashboard])
        config[dashboard] = [f for f in config[dashboard] if f['id'] != filter_id]
        
        if len(config[dashboard]) < original_len:
            self._save_config(config)
            return True
        return False

saved_filter_service = SavedFilterService()
