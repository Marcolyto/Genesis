"""
GENESIS — Cliente LLM Universal.

Soporta Ollama, LM Studio, y cualquier API compatible con OpenAI.
Cada jugador elige su motor y modelo. El modelo se convierte en
el "cerebro" de su civilización.

Ollama:    http://localhost:11434/api/chat
LM Studio: http://localhost:1234/v1/chat/completions
Custom:    cualquier URL compatible OpenAI
"""

import json
import logging
import asyncio
from typing import Optional
from dataclasses import dataclass

logger = logging.getLogger("genesis-llm")


@dataclass
class LLMConfig:
    """Configuración del motor LLM."""
    engine: str = "lmstudio"          # "ollama" | "lmstudio" | "openai"
    model: str = ""                    # nombre del modelo (vacío = el que esté cargado)
    base_url: str = ""                 # se auto-detecta si está vacío
    temperature: float = 0.85
    max_tokens: int = 2048
    context_size: int = 8192

    def __post_init__(self):
        if not self.base_url:
            if self.engine == "ollama":
                self.base_url = "http://localhost:11434"
            elif self.engine == "lmstudio":
                self.base_url = "http://localhost:1234"
            else:
                self.base_url = "http://localhost:1234"

    @property
    def display_name(self) -> str:
        model_str = self.model or "(modelo cargado)"
        return f"{self.engine}:{model_str}"


class LLMClient:
    """
    Cliente universal para llamar LLMs locales.
    Soporta Ollama y LM Studio/OpenAI-compatible.
    """

    def __init__(self, config: LLMConfig):
        self.config = config
        self._session = None

    async def chat(self, system_prompt: str, user_prompt: str,
                   temperature: float = None,
                   max_tokens: int = None,
                   json_mode: bool = True) -> dict:
        """
        Envía un mensaje al LLM y retorna la respuesta parseada.

        Si json_mode=True, intenta parsear como JSON.
        Si falla el parse, retorna {"raw": texto}.
        """
        temp = temperature or self.config.temperature
        tokens = max_tokens or self.config.max_tokens

        if self.config.engine == "ollama":
            text = await self._call_ollama(system_prompt, user_prompt, temp, tokens, json_mode)
        else:
            # LM Studio y cualquier API OpenAI-compatible
            text = await self._call_openai(system_prompt, user_prompt, temp, tokens, json_mode)

        if json_mode:
            return self._parse_json(text)
        return {"raw": text}

    async def check_connection(self) -> dict:
        """Verifica conexión y retorna info del motor."""
        import aiohttp

        try:
            if self.config.engine == "ollama":
                url = f"{self.config.base_url}/api/tags"
                async with aiohttp.ClientSession() as s:
                    async with s.get(url, timeout=aiohttp.ClientTimeout(total=10)) as r:
                        data = await r.json()
                        models = [m["name"] for m in data.get("models", [])]
                        return {"ok": True, "engine": "ollama", "models": models}
            else:
                url = f"{self.config.base_url}/v1/models"
                async with aiohttp.ClientSession() as s:
                    async with s.get(url, timeout=aiohttp.ClientTimeout(total=10)) as r:
                        data = await r.json()
                        models = [m["id"] for m in data.get("data", [])]
                        return {"ok": True, "engine": self.config.engine, "models": models}

        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ── Ollama ─────────────────────────────────────────────

    async def _call_ollama(self, system, user, temp, tokens, json_mode):
        import aiohttp

        payload = {
            "model": self.config.model or "gemma4:26b",
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "stream": False,
            "options": {
                "temperature": temp,
                "num_predict": tokens,
                "num_ctx": self.config.context_size,
            },
        }
        if json_mode:
            payload["format"] = "json"

        url = f"{self.config.base_url}/api/chat"

        async with aiohttp.ClientSession() as session:
            async with session.post(
                url, json=payload,
                timeout=aiohttp.ClientTimeout(total=180)
            ) as resp:
                data = await resp.json()
                return data.get("message", {}).get("content", "")

    # ── LM Studio / OpenAI compatible ──────────────────────

    async def _call_openai(self, system, user, temp, tokens, json_mode):
        import aiohttp

        payload = {
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": temp,
            "max_tokens": tokens,
            "stream": False,
        }

        # Solo agregar model si se especificó (LM Studio usa el cargado)
        if self.config.model:
            payload["model"] = self.config.model

        # JSON forzado via prompt (LM Studio no soporta response_format)

        url = f"{self.config.base_url}/v1/chat/completions"

        async with aiohttp.ClientSession() as session:
            async with session.post(
                url, json=payload,
                timeout=aiohttp.ClientTimeout(total=180)
            ) as resp:
                data = await resp.json()
                choices = data.get("choices", [])
                if choices:
                    return choices[0].get("message", {}).get("content", "")
                return "{}"

    # ── Parsing ────────────────────────────────────────────

    def _parse_json(self, text: str) -> dict:
        """Intenta parsear JSON. Maneja casos comunes de error."""
        if not text:
            return {"error": "respuesta vacía"}

        # Limpiar markdown code blocks
        text = text.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(lines[1:-1]) if len(lines) > 2 else text
        if text.startswith("```json"):
            text = text[7:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()

        try:
            return json.loads(text)
        except json.JSONDecodeError:
            # Intentar encontrar JSON dentro del texto
            start = text.find("{")
            end = text.rfind("}") + 1
            if start >= 0 and end > start:
                try:
                    return json.loads(text[start:end])
                except json.JSONDecodeError:
                    pass
            logger.debug(f"No se pudo parsear JSON: {text[:200]}")
            return {"raw": text, "parse_error": True}


# ── Factory ───────────────────────────────────────────────

def create_llm(engine: str = "lmstudio",
               model: str = "",
               url: str = "") -> LLMClient:
    """Crea un cliente LLM con la configuración dada."""
    config = LLMConfig(engine=engine, model=model, base_url=url)
    return LLMClient(config)


# ── Detección automática ──────────────────────────────────

async def auto_detect() -> Optional[LLMConfig]:
    """
    Detecta automáticamente qué motor LLM está corriendo.
    Prioridad: LM Studio > Ollama
    """
    import aiohttp

    # Probar LM Studio primero (puerto 1234)
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(
                "http://localhost:1234/v1/models",
                timeout=aiohttp.ClientTimeout(total=5)
            ) as r:
                data = await r.json()
                models = [m["id"] for m in data.get("data", [])]
                if models:
                    logger.info(f"Auto-detectado: LM Studio con {models[0]}")
                    return LLMConfig(engine="lmstudio", model=models[0])
    except Exception:
        pass

    # Probar Ollama (puerto 11434)
    try:
        async with aiohttp.ClientSession() as s:
            async with s.get(
                "http://localhost:11434/api/tags",
                timeout=aiohttp.ClientTimeout(total=5)
            ) as r:
                data = await r.json()
                models = [m["name"] for m in data.get("models", [])]
                if models:
                    # Preferir gemma4 si está
                    gemma = [m for m in models if "gemma4" in m]
                    model = gemma[0] if gemma else models[0]
                    logger.info(f"Auto-detectado: Ollama con {model}")
                    return LLMConfig(engine="ollama", model=model)
    except Exception:
        pass

    return None


# ── Test ──────────────────────────────────────────────────

async def test():
    print("Detectando motor LLM...")
    config = await auto_detect()

    if not config:
        print("No se detecto ningun motor LLM corriendo.")
        print("Inicia LM Studio u Ollama primero.")
        return

    print(f"Motor: {config.engine}")
    print(f"Modelo: {config.model}")
    print(f"URL: {config.base_url}")

    client = LLMClient(config)
    info = await client.check_connection()
    print(f"Conexion: {info}")

    print("\nProbando generacion...")
    result = await client.chat(
        system_prompt="Eres un generador de nombres. Responde solo JSON.",
        user_prompt='Genera un nombre aleatorio para un habitante de un mundo social. JSON: {"name": "..."}',
        max_tokens=100,
    )
    print(f"Resultado: {result}")


if __name__ == "__main__":
    asyncio.run(test())
