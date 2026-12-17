"""
VLM Gateway for Real Visual Evidence Ingestion.
Supports:
1. Local Ollama Vision (e.g., moondream, minicpm-v, llava) via http://localhost:11434/api/generate
2. Cloud Vision APIs (OpenAI/Gemini/Groq-compatible)
Outputs strictly structured JSON per Phase 3 Item 12:
- figure_type, title, axes_and_units, series, data_points, period, trend_statement, confidence_score, uncertainties
Records model name, version, and prompt hash. No plaintext credentials logged.
"""
import os
import json
import base64
import hashlib
import logging
import urllib.request
import urllib.error
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

VLM_STRUCTURED_PROMPT = """You are an expert financial visual analyst. Analyze this financial chart/figure and output ONLY a valid JSON object with the following schema:
{
  "figure_type": "bar_chart | line_chart | table | waterfall | pie_chart | other",
  "title": "Exact title of the chart or figure",
  "axes_and_units": {
    "x_axis": "Description and labels of x-axis",
    "y_axis": "Description of y-axis",
    "units": "Millions of USD | Billions of USD | Percent (%) | Number of shares"
  },
  "series": ["List of series names"],
  "data_points": [
    {"label": "quarter or category", "value": "numerical value as string", "unit": "unit"}
  ],
  "period": "Fiscal quarter and year, e.g. Q4 FY26, FY25-FY26",
  "trend_statement": "One concise sentence describing the directional trend depicted",
  "confidence_score": 0.0 to 1.0,
  "uncertainties": ["Any ambiguity or occlusion in the chart"]
}
Do not include markdown code block formatting. Return pure JSON only.
"""

def compute_prompt_hash(prompt: str) -> str:
    return hashlib.sha256(prompt.strip().encode("utf-8")).hexdigest()[:16]

class VLMUnavailableError(Exception):
    pass

class VLMGateway:
    def __init__(
        self,
        provider: str = "ollama",
        model_name: Optional[str] = None,
        ollama_url: str = "http://localhost:11434",
        api_key: Optional[str] = None,
        api_base_url: Optional[str] = None
    ):
        self.provider = provider.lower()
        self.ollama_url = ollama_url
        self.prompt_hash = compute_prompt_hash(VLM_STRUCTURED_PROMPT)
        
        if self.provider == "ollama":
            self.model_name = model_name or os.getenv("OLLAMA_VISION_MODEL", "moondream:latest")
        else:
            self.model_name = model_name or os.getenv("CLOUD_VISION_MODEL", "gpt-4o-mini")
            self.api_key = api_key or os.getenv("VISION_API_KEY", os.getenv("OPENAI_API_KEY", ""))
            self.api_base_url = api_base_url or os.getenv("VISION_API_BASE", "https://api.openai.com/v1")
            
    def encode_image(self, image_path: str) -> str:
        with open(image_path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode("utf-8")
            
    def analyze_figure(self, image_path: str, context: str = "") -> Dict[str, Any]:
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image not found at {image_path}")
            
        b64_image = self.encode_image(image_path)
        
        if self.provider == "ollama":
            return self._call_ollama_vision(b64_image, image_path)
        elif self.provider == "cloud":
            return self._call_cloud_vision(b64_image, image_path)
        else:
            raise VLMUnavailableError(f"Unsupported VLM provider: {self.provider}")
            
    def _call_ollama_vision(self, b64_image: str, image_path: str) -> Dict[str, Any]:
        payload = {
            "model": self.model_name,
            "prompt": VLM_STRUCTURED_PROMPT,
            "images": [b64_image],
            "stream": False,
            "format": "json"
        }
        
        req = urllib.request.Request(
            f"{self.ollama_url}/api/generate",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                raw_response = data.get("response", "{}")
                parsed = json.loads(raw_response)
                parsed["model_name"] = self.model_name
                parsed["provider"] = "ollama"
                parsed["prompt_hash"] = self.prompt_hash
                parsed["source_image"] = image_path
                return parsed
        except urllib.error.URLError as e:
            raise VLMUnavailableError(f"Failed to connect to Ollama at {self.ollama_url}: {e}")
        except json.JSONDecodeError as e:
            raise VLMUnavailableError(f"VLM returned malformed JSON: {e}")
            
    def _call_cloud_vision(self, b64_image: str, image_path: str) -> Dict[str, Any]:
        if not self.api_key:
            raise VLMUnavailableError("Cloud vision API key not provided in environment.")
            
        payload = {
            "model": self.model_name,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": VLM_STRUCTURED_PROMPT},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{b64_image}"}
                        }
                    ]
                }
            ],
            "response_format": {"type": "json_object"}
        }
        
        req = urllib.request.Request(
            f"{self.api_base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}"
            }
        )
        
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                content = data["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                parsed["model_name"] = self.model_name
                parsed["provider"] = "cloud"
                parsed["prompt_hash"] = self.prompt_hash
                parsed["source_image"] = image_path
                return parsed
        except Exception as e:
            raise VLMUnavailableError(f"Cloud VLM call failed: {e}")
