import json
import uuid
import time
import os
from pathlib import Path
from typing import Dict, Any, List, Optional
from stealthops.config import Settings, get_settings
from stealthops.policy.validator import PolicyValidator


class ExperimentStorage:
    """JSON-based machine-readable experiment persistence for M6 Benchmark."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        self.exp_dir = Path(self.settings.data_dir) / "experiments"
        self.exp_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def generate_experiment_id() -> str:
        timestamp_str = time.strftime("%Y%m%d-%H%M%S")
        suffix = uuid.uuid4().hex[:4]
        return f"exp-{timestamp_str}-{suffix}"

    def save_experiment(self, experiment_data: Dict[str, Any]) -> Path:
        """Sanitize secrets and save experiment JSON to data/experiments/."""
        exp_id = experiment_data.get("experiment_id") or self.generate_experiment_id()
        experiment_data["experiment_id"] = exp_id

        # Redact any accidental secret strings in the payload dictionary
        sanitized = self._sanitize_dict(experiment_data)

        file_path = self.exp_dir / f"{exp_id}.json"
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(sanitized, f, indent=2, ensure_ascii=False)

        return file_path

    def load_experiment(self, experiment_id: str) -> Optional[Dict[str, Any]]:
        file_path = self.exp_dir / f"{experiment_id}.json"
        if not file_path.exists():
            return None

        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def list_experiments(self) -> List[Dict[str, Any]]:
        """List all completed experiment sessions sorted by timestamp."""
        results = []
        for p in self.exp_dir.glob("exp-*.json"):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    results.append({
                        "experiment_id": data.get("experiment_id"),
                        "mode": data.get("target_mode"),
                        "timestamp": data.get("timestamp"),
                        "total_tasks": data.get("aggregated_metrics", {}).get("total_tasks", 0),
                        "success_rate": data.get("aggregated_metrics", {}).get("success_rate_pct", 0.0),
                    })
            except Exception:
                continue

        results.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        return results

    def _sanitize_dict(self, data: Any) -> Any:
        """Recursively redact secrets and sensitive strings."""
        if isinstance(data, dict):
            clean_dict = {}
            for k, v in data.items():
                if "api_key" in k.lower() or "secret" in k.lower() or "token" in k.lower():
                    clean_dict[k] = "[REDACTED]"
                else:
                    clean_dict[k] = self._sanitize_dict(v)
            return clean_dict
        elif isinstance(data, list):
            return [self._sanitize_dict(item) for item in data]
        elif isinstance(data, str):
            return PolicyValidator.redact_secrets(data)
        else:
            return data
