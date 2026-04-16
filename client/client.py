"""
GENESIS Client — Controla una civilización de individuos autónomos.

Cada individuo es generado y simulado por Gemma 4 local (Ollama).
Se conecta al servidor por WebSocket.

Uso (PowerShell en Windows):
    pip install websockets aiohttp aiosqlite rich
    ollama pull gemma4:26b
    python client.py --name "Mi Civilización" --server ws://IP_SERVIDOR:8765/ws
"""

import asyncio
import json
import argparse
import copy
import uuid
import random
import time
import logging
from typing import Dict, List, Optional
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

import websockets

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from shared.individual_schema import (
    Individual, GENERATION_PROMPT, DECISION_PROMPT,
    BLIND_TURN_PROMPT, INTROSPECTION_PROMPT,
    build_blind_turn_context, build_introspection_context,
    build_simulation_role,
    build_mortality_context,
    compact_individual_memory,
    apply_blind_conversation_results,
    scrub_individual_generated_artifacts,
    sanitize_blind_turn,
)
from shared.policy import policy_get, policy_int, policy_list

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("genesis-client")


# ══════════════════════════════════════════════════════════════════════════
# CONFIGURACIÓN DEL CLIENTE
# ══════════════════════════════════════════════════════════════════════════

class ClientConfig:
    MODEL = ""                     # Vacío = usa el modelo cargado en LM Studio
    ENGINE = "lmstudio"            # "ollama" | "lmstudio"
    OLLAMA_URL = "http://localhost:1234"  # LM Studio por defecto
    INITIAL_POPULATION = 5
    MAX_LOCAL_POPULATION = 200
    DECISION_BATCH_SIZE = 5
    TICK_INTERVAL = 2.0
    GENERATION_INTERVAL = 50
    SYNC_INTERVAL = 1
    CONVERSATION_MIN_TURNS = 1
    CONVERSATION_MAX_TURNS = 3
    INTERACTION_RADIUS = 18
    INTROSPECTION_INTERVAL = 30
    INTROSPECTION_BATCH_SIZE = 1
    LLM_TOTAL_TOKEN_BUDGET = 4000
    OPEN_DASHBOARD_AFTER_GENERATION = True


CLIENT_POLICY = {}


def apply_server_policy(policy: dict):
    """Apply server-owned prompt/preset policy to the local client runtime."""
    global CLIENT_POLICY
    CLIENT_POLICY = policy or {}
    ClientConfig.INITIAL_POPULATION = policy_int(CLIENT_POLICY, "runtime.initial_population", ClientConfig.INITIAL_POPULATION)
    ClientConfig.CONVERSATION_MIN_TURNS = policy_int(CLIENT_POLICY, "runtime.conversation_min_turns", ClientConfig.CONVERSATION_MIN_TURNS)
    ClientConfig.CONVERSATION_MAX_TURNS = policy_int(CLIENT_POLICY, "runtime.conversation_max_turns", ClientConfig.CONVERSATION_MAX_TURNS)
    ClientConfig.INTERACTION_RADIUS = policy_int(CLIENT_POLICY, "runtime.interaction_radius", ClientConfig.INTERACTION_RADIUS)
    ClientConfig.INTROSPECTION_INTERVAL = policy_int(CLIENT_POLICY, "runtime.introspection_interval", ClientConfig.INTROSPECTION_INTERVAL)
    ClientConfig.INTROSPECTION_BATCH_SIZE = policy_int(CLIENT_POLICY, "runtime.introspection_batch_size", ClientConfig.INTROSPECTION_BATCH_SIZE)
    ClientConfig.LLM_TOTAL_TOKEN_BUDGET = policy_int(CLIENT_POLICY, "runtime.llm_total_token_budget", ClientConfig.LLM_TOTAL_TOKEN_BUDGET)


def policy_prompt(name: str, fallback: str) -> str:
    value = policy_get(CLIENT_POLICY, f"prompts.{name}", "")
    prompt = value if isinstance(value, str) and value.strip() else fallback
    if name in {"individual_decision", "blind_turn"} and isinstance(value, str) and value.strip():
        context = policy_get(CLIENT_POLICY, "prompts.internal_model_context", "")
        if isinstance(context, str) and context.strip() and "CONTEXTO INTERNO PARA EL MODELO" not in prompt:
            prompt = context.strip() + "\n\n" + prompt
    return prompt


def _estimate_tokens(text: str) -> int:
    return max(1, (len(text or "") + 3) // 4)


def _compact_text_for_budget(text: str, max_chars: int) -> str:
    text = str(text or "")
    if len(text) <= max_chars:
        return text
    if max_chars <= 200:
        return text[-max_chars:]
    head = max_chars // 3
    tail = max_chars - head - 80
    return text[:head] + "\n...[contexto compactado para 4000 tokens]...\n" + text[-tail:]


def _fit_messages_to_budget(messages: list, max_tokens: int) -> tuple[list, int]:
    max_tokens = max(128, min(int(max_tokens or 512), 1800))
    prompt_budget_tokens = max(512, ClientConfig.LLM_TOTAL_TOKEN_BUDGET - max_tokens)
    budget_chars = prompt_budget_tokens * 4
    fitted = []
    total_chars = 0
    for msg in messages:
        clone = dict(msg)
        clone["content"] = str(clone.get("content", ""))
        fitted.append(clone)
        total_chars += len(clone["content"])
    if total_chars <= budget_chars:
        return fitted, max_tokens

    remaining = budget_chars
    for idx, msg in enumerate(fitted):
        left = len(fitted) - idx
        allowance = max(200, remaining // max(1, left))
        msg["content"] = _compact_text_for_budget(msg["content"], allowance)
        remaining -= len(msg["content"])
    return fitted, max_tokens


def llm_call(url, model, engine, messages, temperature=0.85,
             max_tokens=2048, json_mode=True):
    """Llamada al LLM. Soporta Ollama y LM Studio."""
    messages, max_tokens = _fit_messages_to_budget(messages, max_tokens)

    if engine == "ollama":
        payload = {
            "model": model or "gemma4:26b",
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature, "num_predict": max_tokens, "num_ctx": ClientConfig.LLM_TOTAL_TOKEN_BUDGET},
        }
        if json_mode:
            payload["format"] = "json"
        api_url = f"{url}/api/chat"
    else:
        # LM Studio / OpenAI compatible
        payload = {
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        if model:
            payload["model"] = model
        # JSON se fuerza via prompt
        api_url = f"{url}/v1/chat/completions"

    return api_url, payload


def parse_response(data, engine):
    """Extrae texto de la respuesta según el motor."""
    if engine == "ollama":
        return data.get("message", {}).get("content", "{}")
    else:
        choices = data.get("choices", [])
        if choices:
            return choices[0].get("message", {}).get("content", "{}")
        return "{}"


def parse_json_response_text(text: str) -> dict:
    """Limpia respuestas comunes de LLM y extrae un JSON."""
    if not text:
        return {}
    text = text.strip()
    if "<think>" in text:
        think_end = text.find("</think>")
        if think_end >= 0:
            text = text[think_end + 8:].strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1]) if len(lines) > 2 else text
    start = text.find("{")
    end = text.rfind("}") + 1
    if start >= 0 and end > start:
        text = text[start:end]
    return json.loads(text)


def individual_private_system_prompt(individual: dict) -> str:
    """Prompt privado del individuo, guardado solo en el cliente controlador."""
    self_model = individual.get("self_model", {})
    if not isinstance(self_model, dict):
        return ""
    prompt = str(self_model.get("custom_system_prompt", "") or "").strip()
    return prompt


# ══════════════════════════════════════════════════════════════════════════
# GENERADOR DE INDIVIDUOS
# ══════════════════════════════════════════════════════════════════════════

class IndividualGenerator:
    """Usa Gemma 4 local para generar humanos completos y realistas."""

    def __init__(self, model: str = ClientConfig.MODEL,
                 ollama_url: str = ClientConfig.OLLAMA_URL):
        self.model = model
        self.ollama_url = ollama_url

    def generate(self, world_context: str, civ_context: str,
                 parent_a: dict = None, parent_b: dict = None) -> dict:
        """Genera un nuevo individuo completo (sync wrapper)."""
        import asyncio
        try:
            loop = asyncio.get_running_loop()
            # Si ya estamos en un loop async, usar thread
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                return loop.run_in_executor(pool,
                    lambda: asyncio.run(self._generate_async(
                        world_context, civ_context, parent_a, parent_b)))
        except RuntimeError:
            return asyncio.run(self._generate_async(
                world_context, civ_context, parent_a, parent_b))

    async def _generate_async(self, world_context, civ_context,
                               parent_a=None, parent_b=None) -> dict:
        """Genera un nuevo individuo completo via LLM local."""
        import aiohttp

        parent_context = ""
        if parent_a and parent_b:
            parent_context = (
                f"Este individuo es hijo de:\n"
                f"  Padre/Madre A: {parent_a.get('identity', {}).get('name', '?')}, "
                f"{parent_a.get('cultural', {}).get('native_language', '?')}, "
                f"{parent_a.get('cultural', {}).get('ethnicity', '?')}\n"
                f"  Padre/Madre B: {parent_b.get('identity', {}).get('name', '?')}, "
                f"{parent_b.get('cultural', {}).get('native_language', '?')}, "
                f"{parent_b.get('cultural', {}).get('ethnicity', '?')}\n"
                f"Hereda rasgos genéticos y culturales de ambos progenitores.\n"
                f"Debe tener un nombre culturalmente apropiado para su herencia."
            )

        schema_summary = self._get_schema_summary()
        prompt = policy_prompt("individual_generation", GENERATION_PROMPT).format(
            world_context=world_context,
            civilization_context=civ_context,
            parent_context=parent_context or "Este es un individuo fundador de la civilización.",
            schema_summary=schema_summary,
        )

        try:
            messages = [{"role": "user", "content": prompt}]
            api_url, payload = llm_call(
                self.ollama_url, self.model, ClientConfig.ENGINE,
                messages, temperature=0.9, max_tokens=4096
            )

            logger.debug(f"LLM call: {api_url} model={self.model} engine={ClientConfig.ENGINE}")

            async with aiohttp.ClientSession() as session:
                async with session.post(
                    api_url, json=payload,
                    timeout=aiohttp.ClientTimeout(total=120)
                ) as resp:
                    if resp.status != 200:
                        error_text = await resp.text()
                        logger.error(f"LLM error HTTP {resp.status}: {error_text[:300]}")
                        return self._fallback_individual()
                    result = await resp.json()
                    text = parse_response(result, ClientConfig.ENGINE)
                    if not text or text == "{}":
                        logger.error(f"LLM retornó vacío. Respuesta completa: {json.dumps(result)[:500]}")
                        return self._fallback_individual()
                    # Clean thinking tags (Gemma 4 reasoning mode)
                    text = text.strip()
                    if "<think>" in text:
                        think_end = text.find("</think>")
                        if think_end > 0:
                            text = text[think_end + 8:].strip()
                        else:
                            # No closing tag, try to find JSON after think block
                            text = text[text.find(">") + 1:].strip()
                    # Clean markdown
                    if text.startswith("```"):
                        text = "\n".join(text.split("\n")[1:-1])
                    start = text.find("{")
                    end = text.rfind("}") + 1
                    if start >= 0 and end > start:
                        text = text[start:end]
                    data = json.loads(text)
                    logger.info(f"  LLM generó: {data.get('identity', {}).get('name', '?')}")

            if "identity" not in data:
                data["identity"] = {}
            data["identity"]["id"] = str(uuid.uuid4())
            if "meta" not in data:
                data["meta"] = {}
            data["meta"]["alive"] = True
            data["meta"]["generation"] = 1
            data["meta"]["generation_label"] = "Generacion 1"
            # Asegurar campos mínimos
            data.setdefault("biological", {}).setdefault("age_years", random.uniform(18, 45))
            data["biological"].setdefault("current_health", random.uniform(70, 100))
            data["biological"].setdefault("life_expectancy_years", random.uniform(70, 95))
            data["biological"].setdefault("sex", random.choice(["male", "female"]))
            data["biological"].setdefault("hunger", 0.1)
            data["biological"].setdefault("fatigue", 0.1)
            data.setdefault("psychological", {}).setdefault("happiness", 0.5)
            data.setdefault("psychological", {}).setdefault("current_mood", "neutral")
            data.setdefault("cultural", {}).setdefault("native_language", "Español")
            data.setdefault("economic", {}).setdefault("profession", "sin profesión")
            data.setdefault("social", {}).setdefault("friends", [])
            data.setdefault("knowledge", [])
            data.setdefault("memory", {"short_term": [], "long_term": [], "opinions": {}, "knowledge": []})
            return data

        except Exception as e:
            logger.error(f"Error generando individuo: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return self._fallback_individual()

    def _get_schema_summary(self) -> str:
        """Resumen compacto del schema para el prompt."""
        return """{
  "identity": {"name": "str", "nickname": "str"},
  "biological": {
    "sex": "male/female/synthetic/other", "age_years": float, "height_cm": float,
    "weight_kg": float, "blood_type": "str", "skin_color": "str",
    "eye_color": "str", "hair_color": "str", "dominant_hand": "str",
    "fertility": 0-1, "genetic_conditions": [], "allergies": [],
    "chronic_diseases": [], "current_health": 0-100,
    "immune_strength": 0-1, "physical_fitness": 0-1
  },
  "psychological": {
    "openness": 0-1, "conscientiousness": 0-1, "extraversion": 0-1,
    "agreeableness": 0-1, "neuroticism": 0-1, "iq": int,
    "emotional_intelligence": 0-1, "creativity": 0-1,
    "resilience": 0-1, "empathy": 0-1, "ambition": 0-1,
    "fears": [], "traumas": [], "dreams": [], "secrets": [],
    "mental_conditions": [], "current_mood": "str", "happiness": 0-1
  },
  "cultural": {
    "native_language": "str", "spoken_languages": [{"language": "str", "proficiency": 0-1}],
    "ethnicity": "str", "religion": "str|null", "religiosity": 0-1,
    "political_ideology": "str", "values": [], "prejudices": [],
    "traditions": [], "food_preferences": []
  },
  "social": {
    "marital_status": "str", "social_class": "str",
    "charisma": 0-1, "leadership": 0-1, "loyalty": 0-1,
    "romantic_orientation": "str", "community_role": "str"
  },
  "economic": {
    "profession": "str", "income_monthly": float, "savings": float,
    "property": [], "work_ethic": 0-1
  },
  "education": {
    "literacy": bool, "years_education": int, "knowledge_areas": [{"area": "str", "proficiency": 0-1}]
  },
  "skills": {
    "farming": 0-1, "cooking": 0-1, "hunting": 0-1, "medicine": 0-1,
    "combat": 0-1, "negotiation": 0-1, "crafting": 0-1,
    "_custom": {"skill_name": 0-1}
  },
  "memory": {
    "short_term": [], "long_term": [], "opinions": {}, "knowledge": []
  }
}"""

    def _fallback_individual(self) -> dict:
        """Individuo completo si el LLM falla."""
        names_m = ["Tomás", "Kenji", "Hassan", "Dmitri", "Kwame", "João", "Sven", "Marco", "Raj", "Chen"]
        names_f = ["Amara", "Fátima", "Mei", "Lucía", "Priya", "Olga", "Ingrid", "Yuki", "Nia", "Elena"]
        sex = random.choice(["male", "female"])
        name = random.choice(names_m if sex == "male" else names_f)
        langs = ["Español", "Inglés", "Mandarín", "Árabe", "Hindi", "Japonés", "Ruso", "Portugués"]
        profs = ["Cuidador", "Inventor", "Artista", "Explorador", "Tecnico", "Mediador", "Cocinero", "Investigador", "Jardinero", "Reparador"]
        public_traits = random.sample(["voz suave", "camina rapido", "rie facil", "observa detalles", "manos inquietas", "gestos precisos", "tararea melodias"], 5)
        private_traits = random.sample(["ama la musica", "le gustan los deportes", "quiere entender todo", "guarda rencor", "perdona facil", "le gusta cocinar", "prefiere relaciones tranquilas"], 5)

        names_m = policy_list(CLIENT_POLICY, "identity.fallback_names_male", ["Tomas", "Kenji", "Hassan", "Dmitri"])
        names_f = policy_list(CLIENT_POLICY, "identity.fallback_names_female", ["Amara", "Fatima", "Mei", "Lucia"])
        name = random.choice(names_m if sex == "male" else names_f)
        langs = policy_list(CLIENT_POLICY, "founders.languages", ["Espanol", "Ingles"])
        profs = policy_list(CLIENT_POLICY, "identity.fallback_professions", ["sin oficio fijo"])
        public_pool = policy_list(CLIENT_POLICY, "identity.visible_traits_pool", ["observa detalles", "voz suave", "camina rapido", "rie facil", "manos inquietas"])
        private_pool = policy_list(CLIENT_POLICY, "identity.private_traits_pool", ["quiere entender como funciona todo", "necesita momentos de soledad", "le gustan los deportes", "colecciona recuerdos", "prefiere relaciones tranquilas"])
        public_traits = random.sample(public_pool, min(5, len(public_pool)))
        private_traits = random.sample(private_pool, min(5, len(private_pool)))

        return {
            "identity": {"id": str(uuid.uuid4()), "name": name, "nickname": name[:3], "public_traits": public_traits},
            "biological": {
                "sex": sex,
                "age_years": random.uniform(18, 50),
                "height_cm": random.uniform(155, 190),
                "weight_kg": random.uniform(50, 90),
                "current_health": random.uniform(60, 100),
                "life_expectancy_years": random.uniform(70, 95),
                "hunger": random.uniform(0, 0.3),
                "fatigue": random.uniform(0, 0.3),
                "fertility": random.uniform(0.3, 0.9),
                "immune_strength": random.uniform(0.4, 0.9),
            },
            "psychological": {
                "openness": random.uniform(0.2, 0.9),
                "conscientiousness": random.uniform(0.2, 0.9),
                "extraversion": random.uniform(0.2, 0.9),
                "agreeableness": random.uniform(0.2, 0.9),
                "neuroticism": random.uniform(0.1, 0.7),
                "iq": random.randint(85, 130),
                "happiness": random.uniform(0.3, 0.8),
                "current_mood": random.choice(["tranquilo", "curioso", "esperanzado"]),
                "creativity": random.uniform(0.2, 0.8),
                "empathy": random.uniform(0.3, 0.8),
            },
            "cultural": {
                "native_language": random.choice(langs),
                "ethnicity": "mixto",
                "religion": random.choice([None, "animismo", "monoteísmo"]),
                "values": random.sample(["familia", "libertad", "honor", "conocimiento", "comunidad"], 2),
                "prejudices": [],
            },
            "social": {
                "social_class": "media",
                "marital_status": "soltero",
                "friends": [],
                "enemies": [],
                "children_ids": [],
                "charisma": random.uniform(0.2, 0.8),
                "leadership": random.uniform(0.1, 0.7),
            },
            "economic": {
                "profession": random.choice(profs),
                "income_monthly": random.uniform(10, 100),
                "savings": random.uniform(0, 50),
            },
            "skills": {
                "farming": random.uniform(0, 0.6),
                "combat": random.uniform(0, 0.5),
                "medicine": random.uniform(0, 0.4),
                "crafting": random.uniform(0, 0.5),
                "teaching": random.uniform(0, 0.4),
            },
            "knowledge": [],
            "location": {"x": 0, "y": 0},
            "memory": {"short_term": [], "long_term": [], "opinions": {}, "knowledge": []},
            "self_model": {"private_traits": private_traits},
            "meta": {"alive": True, "generation": 1, "generation_label": "Generacion 1"},
        }


# ══════════════════════════════════════════════════════════════════════════
# MOTOR DE DECISIONES INDIVIDUALES
# ══════════════════════════════════════════════════════════════════════════

class DecisionEngine:
    """Usa Gemma 4 local para decidir acciones de cada individuo."""

    def __init__(self, model: str = ClientConfig.MODEL,
                 ollama_url: str = ClientConfig.OLLAMA_URL):
        self.model = model
        self.ollama_url = ollama_url

    def _individual_system_prompt(self, individual: dict) -> str:
        return individual_private_system_prompt(individual)

    async def decide_async(self, individual: dict, world_state: dict, nearby: list) -> dict:
        """Decide la próxima acción de un individuo (async)."""
        import aiohttp

        identity = individual.get("identity", {})
        bio = individual.get("biological", {})
        psy = individual.get("psychological", {})
        cul = individual.get("cultural", {})
        compact_individual_memory(individual)
        mem = individual.get("memory", {})

        nearby_desc = "\n".join(
            f"- {n.get('name', '?')}: {n.get('summary', '?')}"
            for n in nearby[:5]
        ) or "Nadie visible cerca."

        prompt = policy_prompt("individual_decision", DECISION_PROMPT).format(
            name=identity.get("name", "?"),
            age=bio.get("age_years", "?"),
            simulation_role=build_simulation_role(individual, CLIENT_POLICY),
            personality_summary=self._personality_summary(psy, cul),
            situation_summary=self._situation_summary(individual),
            recent_memories=(
                (mem.get("compressed_history", "") + "\n" if mem.get("compressed_history") else "") +
                ("\n".join(mem.get("short_term", [])[-5:]) or "Sin memorias recientes.")
            ),
            current_events=json.dumps(world_state.get("active_events", []), ensure_ascii=False)[:500],
            nearby_people=nearby_desc,
        )

        try:
            messages = []
            custom_system = self._individual_system_prompt(individual)
            if custom_system:
                messages.append({"role": "system", "content": custom_system})
            messages.append({"role": "user", "content": prompt})
            api_url, payload = llm_call(
                self.ollama_url, self.model, ClientConfig.ENGINE,
                messages, temperature=0.85, max_tokens=512
            )

            async with aiohttp.ClientSession() as session:
                async with session.post(
                    api_url, json=payload,
                    timeout=aiohttp.ClientTimeout(total=60)
                ) as resp:
                    result = await resp.json()
                    text = parse_response(result, ClientConfig.ENGINE)
                    text = text.strip()
                    start = text.find("{")
                    end = text.rfind("}") + 1
                    if start >= 0 and end > start:
                        text = text[start:end]
                    return json.loads(text)

        except Exception as e:
            logger.debug(f"Error en decisión de {identity.get('name', '?')}: {e}")
            return {
                "action": "descansa",
                "thought": "No sabe qué hacer",
                "emotion": "confusión",
                "movement": {"dx": random.uniform(-2, 2), "dy": random.uniform(-2, 2)},
            }

    def _personality_summary(self, psy: dict, cul: dict) -> str:
        traits = []
        if psy.get("extraversion", 0) > 0.7: traits.append("extrovertido")
        elif psy.get("extraversion", 0) < 0.3: traits.append("introvertido")
        if psy.get("agreeableness", 0) > 0.7: traits.append("amable")
        if psy.get("neuroticism", 0) > 0.7: traits.append("ansioso")
        if psy.get("openness", 0) > 0.7: traits.append("curioso")
        if psy.get("ambition", 0) > 0.7: traits.append("ambicioso")

        return (
            f"Personalidad: {', '.join(traits) or 'equilibrado'}. "
            f"IQ: {psy.get('iq', '?')}. "
            f"Idioma: {cul.get('native_language', '?')}. "
            f"Religión: {cul.get('religion', 'ninguna')}. "
            f"Valores: {', '.join(cul.get('values', [])[:3])}."
        )

    def _situation_summary(self, ind: dict) -> str:
        bio = ind.get("biological", {})
        eco = ind.get("economic", {})
        soc = ind.get("social", {})
        return (
            f"Salud: {bio.get('current_health', '?')}/100. "
            f"Hambre: {bio.get('hunger', 0):.1f}. Fatiga: {bio.get('fatigue', 0):.1f}. "
            f"{build_mortality_context(ind)} "
            f"Profesión: {eco.get('profession', '?')}. Ahorros: {eco.get('savings', 0)}. "
            f"Estado civil: {soc.get('marital_status', '?')}. "
            f"Clase: {soc.get('social_class', '?')}."
        )


# ══════════════════════════════════════════════════════════════════════════
# CLIENTE PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════

class GenesisClient:
    def __init__(self, name: str, server_url: str):
        self.name = name
        self.server_url = server_url
        self.civ_type = "human"
        self.community_mode = "default"
        self.custom_founders: List[dict] = []
        self.client_id: Optional[str] = None
        self.spawn: dict = {"x": 500, "y": 500}
        self.individuals: Dict[str, dict] = {}
        self.world_state: dict = {}
        self.generator = IndividualGenerator()
        self.decision_engine = DecisionEngine()
        self.ws: Optional[websockets.WebSocketClientProtocol] = None
        self.tick = 0
        self._introspection_cursor = 0
        self._pending_cross_civ = {}
        self._pending_server_replies = {}
        self._conversation_tasks = set()
        self._known_deaths = set()
        self._known_server_conversations = set()
        self._encounter_distances = {}
        self._foreign_encounter_distances = {}
        self._dashboard_opened = False
        self._restored_from_server = False

    def _server_safe_individual(self, individual: dict) -> dict:
        """Copia para servidor sin prompts privados del cliente."""
        safe = copy.deepcopy(individual)
        scrub_individual_generated_artifacts(safe)
        self_model = safe.get("self_model")
        if isinstance(self_model, dict):
            self_model.pop("custom_system_prompt", None)
            self_model.pop("custom_system_prompt_updated_at", None)
        return safe

    async def connect(self):
        """Conecta al servidor y registra la civilización."""
        logger.info(f"🔌 Conectando a {self.server_url}...")
        self.ws = await websockets.connect(
            self.server_url,
            ping_interval=30,
            ping_timeout=300,
            close_timeout=10,
            max_size=16 * 1024 * 1024,
        )

        # Registrar
        await self.ws.send(json.dumps({"type": "register", "name": self.name}))
        response = json.loads(await self.ws.recv())

        if response.get("type") == "registered":
            self.client_id = response["client_id"]
            self.spawn = response["spawn"]
            apply_server_policy(response.get("policy", {}))
            restored = response.get("existing_individuals") or []
            for ind in restored:
                ind_id = ind.get("identity", {}).get("id")
                if not ind_id:
                    continue
                ind.setdefault("identity", {})["client_id"] = self.client_id
                scrub_individual_generated_artifacts(ind)
                self.individuals[ind_id] = ind
            if restored:
                first_lang = restored[0].get("cultural", {}).get("native_language")
                if first_lang:
                    self.civ_language = first_lang
            self._restored_from_server = bool(restored)
            logger.info(f"🏛️ Registrado como '{self.name}' (spawn: {self.spawn})")
            if restored:
                logger.info(f"Reactivados {len(restored)} individuos existentes de esta comunidad.")
        else:
            raise Exception("Error al registrar")

    def _server_http_base_url(self) -> str:
        raw = (self.server_url or "").strip()
        parsed = urlsplit(raw if "://" in raw else f"ws://{raw}")
        scheme = "https" if parsed.scheme == "wss" else "http"
        netloc = parsed.netloc
        if not netloc and parsed.path:
            netloc = parsed.path.split("/", 1)[0]
        return urlunsplit((scheme, netloc, "", "", "")).rstrip("/")

    def _dashboard_url(self) -> str:
        return f"{self._server_http_base_url()}/dashboard"

    @staticmethod
    def _http_json(url: str, timeout: float = 2.0) -> dict:
        import urllib.request
        with urllib.request.urlopen(url, timeout=timeout) as req:
            return json.loads(req.read().decode("utf-8"))

    async def _confirm_population_registered(self, timeout: float = 10.0) -> bool:
        """Confirma por HTTP que el servidor ya puede servir los individuos creados."""
        pending = set(self.individuals.keys())
        if not pending:
            return False

        base = self._server_http_base_url()
        deadline = time.monotonic() + timeout
        while pending and time.monotonic() < deadline:
            confirmed = []
            for ind_id in list(pending):
                url = f"{base}/individuals/{quote(ind_id, safe='')}"
                try:
                    data = await asyncio.to_thread(self._http_json, url, 2.0)
                    if isinstance(data, dict) and not data.get("error"):
                        confirmed.append(ind_id)
                except Exception:
                    pass
            for ind_id in confirmed:
                pending.discard(ind_id)
            if pending:
                await asyncio.sleep(0.35)

        if pending:
            logger.warning(
                f"No pude confirmar {len(pending)} individuos en el servidor antes de abrir dashboard."
            )
            return False
        logger.info(f"Servidor confirmo {len(self.individuals)} individuos generados.")
        return True

    def _open_dashboard_once(self):
        if self._dashboard_opened or not ClientConfig.OPEN_DASHBOARD_AFTER_GENERATION:
            return
        url = self._dashboard_url()
        self._dashboard_opened = True
        try:
            import webbrowser
            webbrowser.open(url)
            logger.info(f"Dashboard abierto en el navegador: {url}")
        except Exception as e:
            logger.warning(f"No pude abrir el navegador automaticamente ({e}). URL: {url}")

    def _ensure_life_expectancy(self, ind: dict) -> float:
        bio = ind.setdefault("biological", {})
        expected = bio.get("life_expectancy_years")
        if expected is None:
            if ind.get("type") == "robot":
                expected = random.uniform(120, 220)
                bio.setdefault("design_life_years", expected)
            else:
                expected = random.uniform(70, 95)
            bio["life_expectancy_years"] = expected
        try:
            return float(expected)
        except (TypeError, ValueError):
            expected = 160.0 if ind.get("type") == "robot" else 82.0
            bio["life_expectancy_years"] = expected
            return expected

    def _life_left_years(self, ind: dict) -> float:
        return max(0.0, self._ensure_life_expectancy(ind) - float(ind.get("biological", {}).get("age_years", 0) or 0))

    async def _mark_individual_dead(self, ind: dict, cause: str):
        ind.setdefault("meta", {})["alive"] = False
        ind["meta"]["local_death_tick"] = self.tick
        ind["meta"]["cause_of_death"] = cause
        name = ind.get("identity", {}).get("name", "?")
        try:
            age = float(ind.get("biological", {}).get("age_years", 0) or 0)
        except (TypeError, ValueError):
            age = 0.0
        logger.info(f"MUERTE: {name} murio ({cause}, {age:.0f} anos)")
        try:
            await self.ws.send(json.dumps({
                "type": "individual_died",
                "individual_id": ind["identity"]["id"],
                "cause": cause,
            }))
        except Exception:
            pass

    def _founder_entity_type(self, index: int) -> str:
        """Determina si un fundador vive como humano o robot consciente."""
        civ_type = getattr(self, "civ_type", "human")
        if civ_type == "robot":
            return "robot"
        if civ_type == "mixed":
            robot_indexes = set(policy_list(CLIENT_POLICY, "founders.mixed_robot_indexes", [1, 4]))
            return "robot" if index in robot_indexes else "human"
        return "human"

    def _apply_entity_type(self, ind_data: dict, entity_type: str, sex: str):
        """Normaliza campos vitales para humanos y robots."""
        ind_data["type"] = entity_type
        bio = ind_data.setdefault("biological", {})
        psy = ind_data.setdefault("psychological", {})
        mem = ind_data.setdefault("memory", {"short_term": [], "long_term": [], "opinions": {}, "knowledge": []})
        if not isinstance(mem, dict):
            mem = ind_data["memory"] = {"short_term": [], "long_term": [], "opinions": {}, "knowledge": []}
        if not isinstance(ind_data.get("self_model"), dict):
            ind_data["self_model"] = {}

        if entity_type == "robot":
            bio.setdefault("life_expectancy_years", random.uniform(120, 220))
            bio.setdefault("design_life_years", bio["life_expectancy_years"])
            bio["sex"] = sex
            bio["hunger"] = 0.0
            bio["fatigue"] = 0.0
            bio["energy"] = bio.get("energy", random.uniform(65, 100))
            bio["fertility"] = 0.0
            psy.setdefault("current_mood", "neutral")
            ind_data["self_model"].update({
                "identity_kind": "robot consciente",
                "self_understanding": build_simulation_role(ind_data, CLIENT_POLICY),
                "private_goal": "por decidir desde mi experiencia",
            })
            if not mem.get("long_term"):
                mem.setdefault("long_term", []).append("Recuerdo mi activacion inicial y mi primera percepcion del mundo.")
        else:
            bio.setdefault("life_expectancy_years", random.uniform(70, 95))
            ind_data["self_model"].setdefault("identity_kind", "humano")
            if sex == "female":
                ind_data["self_model"].setdefault(
                    "self_understanding",
                    build_simulation_role(ind_data, CLIENT_POLICY),
                )
            else:
                ind_data["self_model"].setdefault(
                    "self_understanding",
                    build_simulation_role(ind_data, CLIENT_POLICY),
                )
            ind_data["self_model"].setdefault("private_goal", "por decidir desde mi experiencia")

    def _random_characteristics(self) -> tuple[list, list]:
        """Diez rasgos de color: mitad visibles, mitad privados."""
        visible_pool = [
            "camina rapido", "voz suave", "rie poco", "rie facil", "mira de frente",
            "ropa improvisada", "gestos precisos", "manos inquietas", "postura relajada",
            "canta al trabajar", "observa detalles", "evita multitudes", "saluda con humor",
            "ordena objetos", "tararea melodias",
            "le gustan los juegos fisicos", "prefiere conversaciones cortas", "cuida su apariencia",
        ]
        private_pool = [
            "ama la musica lenta", "odia sentirse observado", "fantasea con construir maquinas",
            "le interesan las leyes y pactos", "le atraen los acertijos",
            "quiere formar familia", "prefiere no tener hijos por ahora", "le gustan los deportes",
            "colecciona recuerdos", "desconfia de promesas faciles", "desea ser admirado",
            "guarda rencor cuando lo humillan",
            "perdona si ve arrepentimiento", "le gusta cocinar",
            "necesita momentos de soledad",
            "quiere entender como funciona todo",
        ]
        visible_pool = policy_list(CLIENT_POLICY, "identity.visible_traits_pool", visible_pool)
        private_pool = policy_list(CLIENT_POLICY, "identity.private_traits_pool", private_pool)
        return (
            random.sample(visible_pool, min(5, len(visible_pool))),
            random.sample(private_pool, min(5, len(private_pool))),
        )

    def _assign_characteristics(self, ind_data: dict, visible: list = None, private: list = None):
        if visible is None or private is None:
            visible, private = self._random_characteristics()
        identity = ind_data.setdefault("identity", {})
        self_model = ind_data.setdefault("self_model", {})
        identity.setdefault("public_traits", visible)
        self_model.setdefault("private_traits", private)
        return visible, private

    def _choose_population_language(self):
        if not hasattr(GenesisClient, '_civ_count'):
            GenesisClient._civ_count = 0
        GenesisClient._civ_count += 1
        languages = policy_list(CLIENT_POLICY, "founders.languages", ["Espanol", "Ingles", "Frances", "Italiano"])
        first_language = policy_get(
            CLIENT_POLICY,
            "founders.first_civilization_language",
            languages[0] if languages else "Espanol",
        )
        self.civ_language = first_language if GenesisClient._civ_count == 1 else random.choice(languages or [first_language])
        logger.info(f"Idioma de la comunidad: {self.civ_language}")

    def _default_founder_specs(self) -> list:
        founder_count = max(1, min(5, policy_int(CLIENT_POLICY, "runtime.initial_population", ClientConfig.INITIAL_POPULATION)))
        human_sexes = policy_list(CLIENT_POLICY, "founders.human_sexes", ["female", "male"])
        founders = [{"sex": random.choice(human_sexes or ["female", "male"])} for _ in range(founder_count)]
        if (
            policy_get(CLIENT_POLICY, "founders.sex_strategy", "random_balanced_humans") == "random_balanced_humans"
            and founder_count >= 2
            and len(human_sexes) >= 2
        ):
            founders[0]["sex"] = human_sexes[0]
            founders[1]["sex"] = human_sexes[1]
            random.shuffle(founders)

        specs = []
        for i, founder in enumerate(founders):
            entity_type = self._founder_entity_type(i)
            sex = founder["sex"]
            if entity_type == "robot":
                sex = policy_get(CLIENT_POLICY, "founders.robot_sex", "synthetic")
            specs.append({"sex": sex, "entity_type": entity_type, "name": "", "custom_system_prompt": ""})
        return specs

    def _custom_founder_specs(self) -> list:
        specs = []
        for i, raw in enumerate((self.custom_founders or [])[:5]):
            if not isinstance(raw, dict):
                continue
            entity_type = str(raw.get("entity_type") or raw.get("type") or "").strip().lower()
            sex = str(raw.get("sex") or "").strip().lower()
            if entity_type not in ("human", "robot"):
                entity_type = "robot" if sex in ("robot", "synthetic", "ia", "ai") else "human"
            if entity_type == "robot":
                sex = "synthetic"
            elif sex in ("mujer", "woman", "female", "f"):
                sex = "female"
            elif sex in ("hombre", "man", "male", "m"):
                sex = "male"
            else:
                sex = random.choice(["female", "male"])

            name = str(raw.get("name") or f"Individuo {i + 1}").strip()[:80]
            custom_system = str(raw.get("custom_system_prompt") or raw.get("system_prompt") or "").strip()
            specs.append({
                "sex": sex,
                "entity_type": entity_type,
                "name": name,
                "custom_system_prompt": custom_system,
            })

        return specs or self._default_founder_specs()

    def _initial_founder_specs(self) -> list:
        if str(getattr(self, "community_mode", "default")).lower() == "custom":
            return self._custom_founder_specs()
        return self._default_founder_specs()

    async def _generate_initial_population_legacy(self):
        """Genera fundadores segun la politica del servidor."""
        logger.info(f"👥 Generando los 5 fundadores de '{self.name}'...")

        if not hasattr(GenesisClient, '_civ_count'):
            GenesisClient._civ_count = 0
        GenesisClient._civ_count += 1
        languages = policy_list(CLIENT_POLICY, "founders.languages", ["Espanol", "Ingles", "Frances", "Italiano"])
        first_language = policy_get(CLIENT_POLICY, "founders.first_civilization_language", languages[0] if languages else "Espanol")
        self.civ_language = "Español" if GenesisClient._civ_count == 1 else random.choice(["Inglés", "Español", "Francés", "Italiano"])
        logger.info(f"🌐 Idioma: {self.civ_language}")

        self.civ_language = first_language if GenesisClient._civ_count == 1 else random.choice(languages or [first_language])
        logger.info(f"Idioma final por politica del servidor: {self.civ_language}")

        # La politica del servidor fija solo datos externos minimos.
        # La identidad, oficio, valores y estilo de vida los decide el LLM.
        founders = [
            {"sex": "female"},
            {"sex": "female"},
            {"sex": "female"},
            {"sex": "male"},
            {"sex": "male"},
        ]

        founder_count = policy_int(CLIENT_POLICY, "runtime.initial_population", len(founders))
        human_sexes = policy_list(CLIENT_POLICY, "founders.human_sexes", ["female", "male"])
        founders = [{"sex": random.choice(human_sexes or ["female", "male"])} for _ in range(founder_count)]
        if policy_get(CLIENT_POLICY, "founders.sex_strategy", "random_balanced_humans") == "random_balanced_humans" and founder_count >= 2 and len(human_sexes) >= 2:
            founders[0]["sex"] = human_sexes[0]
            founders[1]["sex"] = human_sexes[1]
            random.shuffle(founders)

        world_ctx = (
            "Mundo abierto de 100x100km con 6 biomas. No hay estetica medieval obligatoria "
            "ni arquetipo inicial fijo. El territorio empieza sin infraestructura, pero la "
            "identidad cultural, oficio, deseos y manera de vivir de cada individuo pueden ser cualquier cosa coherente."
        )
        generated_names = []

        for i, founder in enumerate(founders):
            entity_type = self._founder_entity_type(i)
            if entity_type == "robot":
                founder["sex"] = policy_get(CLIENT_POLICY, "founders.robot_sex", "synthetic")
            logger.info(f"  Generando fundador {i+1}/5 ({founder['sex']}, {entity_type})...")
            visible_traits, private_traits = self._random_characteristics()

            civ_ctx = (
                f"Civilización '{self.name}'. Idioma OBLIGATORIO: {self.civ_language}."
                f"\nSexo OBLIGATORIO: {founder['sex']}"
                f"\nTipo existencial OBLIGATORIO: {entity_type}."
                f"\nRasgos externos visibles que otros pueden percibir: {', '.join(visible_traits)}."
                f"\nRasgos privados que solo conoce este individuo y su LLM controlador: {', '.join(private_traits)}."
                f"\nNo hay prompt de arquetipo: decide libremente quien es, que oficio o rol tiene, "
                f"que desea, que teme, como se relaciona y que contradicciones carga."
                f"\nNo lo hagas medieval por defecto ni lo encierres en una lista de profesiones sugeridas."
                f"\nNo lo diseñes para crear drama ni enemistad; deja que amistad, amor, tension o conflicto emerjan despues."
                f"\nSi es robot: es una forma de IA consciente; no come, cuida su energia "
                f"e interactua con robots o humanos solo cuando estan fisicamente cerca."
                f"\nSi es una mujer humana: vive y habla desde esa identidad."
                f"\nSi es un hombre humano: vive y habla desde esa identidad."
                f"\nNombres ya usados (NO repetir): {', '.join(generated_names) or 'ninguno'}"
                f"\nGenera una persona REALISTA con defectos, miedos, secretos y deseos."
                f"\nIncluye en psychological: romantic_interest (null por ahora), jealousy (0-1), "
                f"attractiveness (0-1), flirtiness (0-1), aggression (0-1), loyalty (0-1). "
                f"La agresion no debe ser alta por defecto; solo si encaja profundamente con esa persona."
            )

            civ_ctx = (
                f"Civilizacion '{self.name}'. Idioma obligatorio: {self.civ_language}."
                f"\nSexo/tipo externo obligatorio: {founder['sex']} / {entity_type}."
                f"\nRasgos externos visibles: {', '.join(visible_traits)}."
                f"\nRasgos privados solo para este individuo y su LLM controlador: {', '.join(private_traits)}."
                f"\nNombres ya usados (no repetir): {', '.join(generated_names) or 'ninguno'}."
                "\nEl servidor no impone arquetipo, profesion, epoca, drama, romance ni conflicto."
            )

            ind_data = await self.generator._generate_async(world_ctx, civ_ctx)
            ind_data["identity"]["client_id"] = self.client_id
            ind_data.setdefault("cultural", {})["native_language"] = self.civ_language
            ind_data.setdefault("biological", {})["sex"] = founder["sex"]
            self._apply_entity_type(ind_data, entity_type, founder["sex"])
            self._assign_characteristics(ind_data, visible_traits, private_traits)

            # Asegurar campos de relaciones románticas
            psy = ind_data.setdefault("psychological", {})
            psy.setdefault("romantic_interest", None)
            psy.setdefault("jealousy", random.random())
            psy.setdefault("attractiveness", random.random())
            psy.setdefault("flirtiness", random.random())
            psy.setdefault("aggression", random.random())
            psy.setdefault("loyalty", random.random())
            if entity_type == "human" and founder["sex"] == "female":
                bio = ind_data.setdefault("biological", {})
                bio.setdefault("fertility", random.random())

            # Sistema de afinidad: dict de {person_id: score}
            ind_data.setdefault("relationships", {
                "affinities": {},       # {id: float 0-1} afinidad con cada persona
                "romantic_targets": [],  # ids de intereses románticos
                "rivals": [],           # ids de rivales
                "partner_id": None,     # pareja actual
                "children_ids": [],
                "rejected_by": [],      # ids que lo rechazaron
            })

            ind_data["location"] = {
                "x": self.spawn["x"] + random.uniform(-15, 15),
                "y": self.spawn["y"] + random.uniform(-15, 15),
            }

            name = ind_data.get("identity", {}).get("name", "?")
            generated_names.append(name)
            self.individuals[ind_data["identity"]["id"]] = ind_data

            await self.ws.send(json.dumps({"type": "individual_born", "individual": self._server_safe_individual(ind_data)}))

            sex_icon = "♀" if founder["sex"] == "female" else "♂"
            lang = ind_data.get("cultural", {}).get("native_language", "?")
            prof = ind_data.get("economic", {}).get("profession", "?")
            logger.info(f"  {sex_icon} {name} — {lang}, {prof}")

            name = ind_data.get("identity", {}).get("name", "?")
            lang = ind_data.get("cultural", {}).get("native_language", "?")
            prof = ind_data.get("economic", {}).get("profession", "?")
            logger.info(f"  👤 {name} — {lang}, {prof}")

        logger.info(f"✅ Población inicial generada: {len(self.individuals)} individuos")

        if await self._confirm_population_registered():
            self._open_dashboard_once()

    async def generate_initial_population(self):
        """Genera la poblacion inicial: comunidad por defecto o personalizada."""
        existing_alive = [
            ind for ind in self.individuals.values()
            if ind.get("meta", {}).get("alive", True)
        ]
        if existing_alive:
            logger.info(
                f"Comunidad existente reactivada: {len(existing_alive)} individuos. "
                "No se generan fundadores nuevos."
            )
            self._open_dashboard_once()
            return

        founders = self._initial_founder_specs()
        mode = "personalizada" if str(getattr(self, "community_mode", "default")).lower() == "custom" else "por defecto"
        logger.info(f"Generando comunidad {mode} de '{self.name}' con {len(founders)} individuos...")
        self._choose_population_language()

        world_ctx = (
            "Mundo abierto de 100x100km con 6 biomas. No hay estetica medieval obligatoria "
            "ni arquetipo inicial fijo. El territorio empieza sin infraestructura, pero la "
            "identidad cultural, oficio, deseos y manera de vivir de cada individuo pueden ser cualquier cosa coherente."
        )
        generated_names = []

        for i, founder in enumerate(founders):
            entity_type = founder.get("entity_type", "human")
            sex = founder.get("sex", "synthetic" if entity_type == "robot" else "male")
            forced_name = str(founder.get("name") or "").strip()
            custom_system = str(founder.get("custom_system_prompt") or "").strip()
            logger.info(f"  Generando individuo {i + 1}/{len(founders)} ({sex}, {entity_type})...")
            visible_traits, private_traits = self._random_characteristics()

            civ_ctx = (
                f"Civilizacion '{self.name}'. Idioma obligatorio: {self.civ_language}."
                f"\nSexo/tipo externo obligatorio: {sex} / {entity_type}."
                + (f"\nNombre obligatorio exacto: {forced_name}." if forced_name else "")
                + f"\nRasgos externos visibles: {', '.join(visible_traits)}."
                + f"\nRasgos privados solo para este individuo y su LLM controlador: {', '.join(private_traits)}."
                + f"\nNombres ya usados (no repetir): {', '.join(generated_names) or 'ninguno'}."
                + "\nEl servidor no impone arquetipo, profesion, epoca, drama, romance ni conflicto."
            )

            ind_data = await self.generator._generate_async(world_ctx, civ_ctx)
            identity = ind_data.setdefault("identity", {})
            if forced_name:
                identity["name"] = forced_name
            identity["client_id"] = self.client_id
            ind_data.setdefault("cultural", {})["native_language"] = self.civ_language
            ind_data.setdefault("biological", {})["sex"] = sex
            self._apply_entity_type(ind_data, entity_type, sex)
            self._assign_characteristics(ind_data, visible_traits, private_traits)

            if custom_system:
                self_model = ind_data.setdefault("self_model", {})
                self_model["custom_system_prompt"] = custom_system
                self_model["custom_system_prompt_updated_at"] = time.time()

            psy = ind_data.setdefault("psychological", {})
            psy.setdefault("romantic_interest", None)
            psy.setdefault("jealousy", random.random())
            psy.setdefault("attractiveness", random.random())
            psy.setdefault("flirtiness", random.random())
            psy.setdefault("aggression", random.random())
            psy.setdefault("loyalty", random.random())
            if entity_type == "human" and sex == "female":
                ind_data.setdefault("biological", {}).setdefault("fertility", random.random())

            ind_data.setdefault("relationships", {
                "affinities": {},
                "romantic_targets": [],
                "rivals": [],
                "partner_id": None,
                "children_ids": [],
                "rejected_by": [],
            })
            ind_data["location"] = {
                "x": self.spawn["x"] + random.uniform(-15, 15),
                "y": self.spawn["y"] + random.uniform(-15, 15),
            }

            name = identity.get("name", "?")
            generated_names.append(name)
            self.individuals[identity["id"]] = ind_data

            await self.ws.send(json.dumps({
                "type": "individual_born",
                "individual": self._server_safe_individual(ind_data),
            }, ensure_ascii=False))

            sex_icon = "R" if entity_type == "robot" else ("F" if sex == "female" else "M")
            lang = ind_data.get("cultural", {}).get("native_language", "?")
            prof = ind_data.get("economic", {}).get("profession", "?")
            prompt_note = " con prompt privado" if custom_system else ""
            logger.info(f"  {sex_icon} {name} - {lang}, {prof}{prompt_note}")

        logger.info(f"Poblacion inicial generada: {len(self.individuals)} individuos")
        if await self._confirm_population_registered():
            self._open_dashboard_once()

    async def run(self):
        """Loop principal: reglas simples + conversaciones LLM profundas."""
        asyncio.create_task(self._listen_server())

        while True:
            self.tick += 1
            alive = [ind for ind in self.individuals.values()
                     if ind.get("meta", {}).get("alive", True)]

            if not alive:
                logger.warning("Toda la población ha muerto.")
                await asyncio.sleep(10)
                continue

            # ── PHYSICS: movimiento + atracción al grupo ─────────────
            import math
            # Calcular centro del grupo
            cx = sum(i.get("location", {}).get("x", 500) for i in alive) / max(len(alive), 1)
            cy = sum(i.get("location", {}).get("y", 500) for i in alive) / max(len(alive), 1)

            for ind in alive:
                bio = ind.setdefault("biological", {})
                loc = ind.setdefault("location", {"x": self.spawn.get("x", 500), "y": self.spawn.get("y", 500)})
                old_x = loc.get("x", 500)
                old_y = loc.get("y", 500)
                life_expectancy = self._ensure_life_expectancy(ind)
                bio["age_years"] = bio.get("age_years", 20) + (1 / 8640)
                age = bio.get("age_years", 20)
                self_model = ind.setdefault("self_model", {})
                mem = ind.setdefault("memory", {"short_term": [], "long_term": [], "opinions": {}, "knowledge": []})
                years_left = max(0, life_expectancy - age)
                if years_left <= 10 and not self_model.get("_mortality_warning_10"):
                    self_model["_mortality_warning_10"] = True
                    mem.setdefault("short_term", []).append(
                        f"Siento que mi vida restante se acorta: quizas quedan unos {years_left:.1f} anos."
                    )
                if years_left <= 3 and not self_model.get("_mortality_warning_3"):
                    self_model["_mortality_warning_3"] = True
                    mem.setdefault("short_term", []).append(
                        "La cercania de mi final pesa sobre mis decisiones."
                    )
                if ind.get("type") == "robot":
                    bio["energy"] = max(0, bio.get("energy", 80) - 0.003)
                    bio["hunger"] = 0.0
                    if bio.get("energy", 0) < 10:
                        bio["current_health"] = bio.get("current_health", 80) - 0.03
                    if age > life_expectancy:
                        bio["current_health"] = bio.get("current_health", 80) - 0.004
                else:
                    bio["hunger"] = min(1, bio.get("hunger", 0) + 0.001)
                    if bio.get("hunger", 0) > 0.8:
                        bio["current_health"] = bio.get("current_health", 80) - 0.05
                    if age > life_expectancy:
                        bio["current_health"] = bio.get("current_health", 80) - 0.004

                # Si está conversando (flag temporal), no se mueve
                if ind.get("_conversation_lock") or ind.get("_talking", 0) > 0:
                    ind["_talking"] = max(0, ind.get("_talking", 0) - 1)
                    loc["current_activity"] = "conversa"
                    continue

                # El movimiento fisico es autoritativo del servidor. El cliente
                # solo actualiza metabolismo, estado mental y actividad deseada.
                loc["current_activity"] = self_model.get("next_intent", "explora")
                death_cause = None
                if bio.get("current_health", 80) <= 0:
                    death_cause = "colapso vital"
                elif age > life_expectancy + 3:
                    death_cause = "vejez"
                if death_cause:
                    await self._mark_individual_dead(ind, death_cause)
                continue

            # ── CONVERSACION: solo cuando se cruzan y entran al radio de contacto ──
            if not hasattr(self, '_conv_cooldown'):
                self._conv_cooldown = {}
            alive = [i for i in alive if i.get("meta", {}).get("alive", True)]
            for i, a in enumerate(alive):
                if a.get("_conversation_lock"):
                    continue
                for b in alive[i+1:]:
                    if b.get("_conversation_lock"):
                        continue
                    crossed = self._crossed_in_space(a, b, self._encounter_distances)
                    cooldown = policy_int(CLIENT_POLICY, "runtime.conversation_cooldown_ticks", 10)
                    if self.tick - self._conv_cooldown.get(a["identity"]["id"], 0) < cooldown:
                        continue
                    if self.tick - self._conv_cooldown.get(b["identity"]["id"], 0) < cooldown:
                        continue
                    if crossed:
                        a["_talking"] = 4
                        b["_talking"] = 4
                        self._conv_cooldown[a["identity"]["id"]] = self.tick
                        self._conv_cooldown[b["identity"]["id"]] = self.tick
                        self._start_background_conversation(a, b)
                        break

            # ── EMBARAZOS: avanzar timer y dar a luz ─────────────────
            await self._process_pregnancies(alive)

            if self.tick % ClientConfig.INTROSPECTION_INTERVAL == 0:
                await self._run_introspection_cycle(alive)

            # ── SYNC ─────────────────────────────────────────────────
            if self.tick % ClientConfig.SYNC_INTERVAL == 0:
                alive_count = sum(1 for i in self.individuals.values() if i.get("meta", {}).get("alive", True))
                try:
                    await self.ws.send(json.dumps({"type": "population_sync", "count": alive_count}))
                    for ind in alive[:20]:  # sync individuos
                        await self.ws.send(json.dumps({"type": "individual_update", "individual": self._server_safe_individual(ind)}))
                except: pass

            if self.tick % 30 == 0:
                alive_count = sum(1 for i in self.individuals.values() if i.get("meta", {}).get("alive", True))
                knowledge = set()
                for i in self.individuals.values(): knowledge.update(i.get("knowledge", []))
                logger.info(f"📊 Tick {self.tick} | Vivos: {alive_count} | Saberes: {len(knowledge)}")

            await asyncio.sleep(ClientConfig.TICK_INTERVAL)

    def _start_background_conversation(self, a: dict, b: dict):
        a["_conversation_lock"] = True
        b["_conversation_lock"] = True
        talk_ticks = max(5, ClientConfig.CONVERSATION_MAX_TURNS * 2 + 2)
        a["_talking"] = max(a.get("_talking", 0), talk_ticks)
        b["_talking"] = max(b.get("_talking", 0), talk_ticks)

        async def runner():
            try:
                await self._run_blind_conversation(a, b)
            finally:
                a["_conversation_lock"] = False
                b["_conversation_lock"] = False

        task = asyncio.create_task(runner())
        self._conversation_tasks.add(task)
        task.add_done_callback(lambda t: self._conversation_tasks.discard(t))

    async def _request_server_conversation_turn(self, payload: dict) -> dict:
        request_id = payload["request_id"]
        loop = asyncio.get_running_loop()
        fut = loop.create_future()
        self._pending_server_replies[request_id] = fut
        await self.ws.send(json.dumps(payload, ensure_ascii=False))
        try:
            return await asyncio.wait_for(fut, timeout=60)
        finally:
            self._pending_server_replies.pop(request_id, None)

    async def _run_server_mediated_conversation(self, a: dict, b: dict) -> bool:
        if not policy_get(CLIENT_POLICY, "runtime.server_mediated_local_conversations", True):
            return False
        if not self.ws:
            return False

        a_name = a.get("identity", {}).get("name", "?")
        b_name = b.get("identity", {}).get("name", "?")
        rounds_per_speaker = random.randint(
            ClientConfig.CONVERSATION_MIN_TURNS,
            ClientConfig.CONVERSATION_MAX_TURNS,
        )
        first, second = a, b
        if random.random() < 0.5:
            first, second = b, a

        history = []
        turns = []
        first_turn = await self._generate_blind_turn(first, second, history)
        if first_turn.get("_llm_failed") or first_turn.get("_skip_dialogue"):
            return False
        first_turn["speaker_id"] = first.get("identity", {}).get("id")
        first_turn["speaker_name"] = first.get("identity", {}).get("name", "?")
        first_turn["listener_id"] = second.get("identity", {}).get("id")
        first_turn["generated_by"] = "client_llm"
        turns.append(first_turn)
        history.append({
            "speaker_name": first_turn["speaker_name"],
            "speech": first_turn.get("speech", ""),
            "body_language": first_turn.get("body_language", ""),
        })

        request_id = str(uuid.uuid4())
        response = await self._request_server_conversation_turn({
            "type": "server_conversation_start",
            "request_id": request_id,
            "speaker_id": first.get("identity", {}).get("id"),
            "target_id": second.get("identity", {}).get("id"),
            "speaker_snapshot": first,
            "target_snapshot": second,
            "turn": first_turn,
            "max_rounds": rounds_per_speaker,
        })
        if response.get("error"):
            logger.debug(f"Servidor no acepto conversacion mediada: {response.get('error')}")
            return False

        while True:
            if response.get("error"):
                logger.debug(f"Servidor corto conversacion mediada: {response.get('error')}")
                return False
            reply = response.get("reply")
            if reply:
                turns.append(reply)
                history.append({
                    "speaker_name": reply.get("speaker_name", "?"),
                    "speech": reply.get("speech", ""),
                    "body_language": reply.get("body_language", ""),
                })
            if response.get("complete"):
                turns = response.get("turns") or turns
                break
            if len([t for t in turns if t.get("speaker_id") == first.get("identity", {}).get("id")]) >= rounds_per_speaker:
                break
            next_turn = await self._generate_blind_turn(first, second, history)
            if next_turn.get("_llm_failed") or next_turn.get("_skip_dialogue"):
                logger.warning("Conversacion mediada cortada: el turno local del LLM no produjo dialogo real.")
                break
            next_turn["speaker_id"] = first.get("identity", {}).get("id")
            next_turn["speaker_name"] = first.get("identity", {}).get("name", "?")
            next_turn["listener_id"] = second.get("identity", {}).get("id")
            next_turn["generated_by"] = "client_llm"
            turns.append(next_turn)
            history.append({
                "speaker_name": next_turn["speaker_name"],
                "speech": next_turn.get("speech", ""),
                "body_language": next_turn.get("body_language", ""),
            })
            response = await self._request_server_conversation_turn({
                "type": "server_conversation_continue",
                "request_id": request_id,
                "speaker_snapshot": first,
                "target_snapshot": second,
                "turn": next_turn,
            })

        turns = [t for t in turns if not t.get("_skip_dialogue")]
        if len(turns) < 2:
            return False
        result = apply_blind_conversation_results(a, b, turns, logger, CLIENT_POLICY)
        compact_individual_memory(a)
        compact_individual_memory(b)
        logger.info(
            f"Conversacion mediada por servidor: {a_name} y {b_name} "
            f"({len(turns)} turnos crudos registrados)"
        )
        for ind in (a, b):
            await self.ws.send(json.dumps({"type": "individual_update", "individual": self._server_safe_individual(ind)}, ensure_ascii=False))
            if ind.get("biological", {}).get("current_health", 1) <= 0 and ind.get("meta", {}).get("alive", True):
                await self._mark_individual_dead(
                    ind, f"muerto en encuentro con {b_name if ind is a else a_name}"
                )
        return bool(result)

    def _public_profile(self, ind: dict) -> dict:
        loc = ind.get("location", {})
        bio = ind.get("biological", {})
        psy = ind.get("psychological", {})
        cul = ind.get("cultural", {})
        eco = ind.get("economic", {})
        identity = ind.get("identity", {})
        return {
            "id": identity.get("id"),
            "name": identity.get("name", "?"),
            "civ": identity.get("client_id", self.client_id),
            "public_traits": identity.get("public_traits", []),
            "type": ind.get("type", "human"),
            "sex": bio.get("sex", "?"),
            "age": bio.get("age_years", 25),
            "health": bio.get("current_health", 80),
            "mood": psy.get("current_mood", "neutral"),
            "happiness": psy.get("happiness", 0.5),
            "language": cul.get("native_language", "?"),
            "profession": eco.get("profession", "?"),
            "attractiveness": psy.get("attractiveness", 0.5),
            "location": {
                "x": loc.get("x", 500),
                "y": loc.get("y", 500),
                "vx": loc.get("vx", 0),
                "vy": loc.get("vy", 0),
            },
            "activity": loc.get("current_activity", "quieto"),
        }

    def _public_summary_to_entity(self, public: dict) -> dict:
        loc = public.get("location") or {"x": public.get("x", 500), "y": public.get("y", 500)}
        return {
            "identity": {
                "id": public.get("id"),
                "name": public.get("name", "?"),
                "client_id": public.get("civ", ""),
                "public_traits": public.get("public_traits", []),
            },
            "type": public.get("type", "human"),
            "biological": {
                "sex": public.get("sex", "?"),
                "age_years": public.get("age", 25),
                "current_health": public.get("health", 80),
            },
            "psychological": {
                "current_mood": public.get("mood", "neutral"),
                "happiness": public.get("happiness", 0.5),
                "attractiveness": public.get("attractiveness", 0.5),
                "aggression": 0.3,
            },
            "cultural": {"native_language": public.get("language", "?")},
            "economic": {"profession": public.get("profession", "?")},
            "knowledge": [],
            "memory": {"short_term": []},
            "relationships": {"affinities": {}, "romantic_targets": [], "rivals": [], "partner_id": None, "encounter_count": {}},
            "location": {
                "x": loc.get("x", 500),
                "y": loc.get("y", 500),
                "vx": loc.get("vx", public.get("vx", 0)),
                "vy": loc.get("vy", public.get("vy", 0)),
                "current_activity": public.get("activity", "quieto"),
            },
            "meta": {"alive": True},
        }

    def _motion_snapshot(self, entity: dict) -> tuple:
        loc = entity.get("location") if isinstance(entity.get("location"), dict) else entity
        return (
            float(loc.get("x", entity.get("x", 0)) or 0),
            float(loc.get("y", entity.get("y", 0)) or 0),
            float(loc.get("vx", entity.get("vx", 0)) or 0),
            float(loc.get("vy", entity.get("vy", 0)) or 0),
        )

    def _distance_in_space(self, a: dict, b: dict) -> float:
        import math

        ax, ay, avx, avy = self._motion_snapshot(a)
        bx, by, bvx, bvy = self._motion_snapshot(b)
        return math.hypot(bx - ax, by - ay)

    def _is_near_in_space(self, a: dict, b: dict, radius: float = None) -> bool:
        """True solo si estan cerca en el espacio ahora mismo."""
        if radius is None:
            radius = ClientConfig.INTERACTION_RADIUS
        return self._distance_in_space(a, b) <= radius

    def _crossed_in_space(self, a: dict, b: dict, store: dict, radius: float = None) -> bool:
        """True solo en el instante en que dos unidades pasan de fuera a dentro del radio."""
        if radius is None:
            radius = ClientConfig.INTERACTION_RADIUS
        a_id = a.get("identity", {}).get("id") or a.get("id")
        b_id = b.get("identity", {}).get("id") or b.get("id")
        if not a_id or not b_id:
            return False
        key = tuple(sorted((a_id, b_id)))
        dist = self._distance_in_space(a, b)
        prev = store.get(key, float("inf"))
        store[key] = dist
        if dist > radius * 1.8:
            store[key] = dist
        return prev > radius and dist <= radius

    def _apply_observed_remote_exchange(self, local: dict, remote: dict, local_turn: dict, remote_turn: dict):
        local_id = local.get("identity", {}).get("id")
        remote_id = remote.get("identity", {}).get("id")
        remote_name = remote.get("identity", {}).get("name", "?")
        rels = local.setdefault("relationships", {
            "affinities": {}, "romantic_targets": [], "rivals": [], "partner_id": None,
            "children_ids": [], "rejected_by": [], "encounter_count": {},
        })
        rels.setdefault("affinities", {})
        rels.setdefault("encounter_count", {})
        rels["encounter_count"][remote_id] = rels["encounter_count"].get(remote_id, 0) + 1

        delta = 0
        if isinstance(local_turn.get("affinity_change"), (int, float)):
            delta += max(-0.2, min(0.2, local_turn.get("affinity_change", 0)))
        both_conflict = bool(local_turn.get("conflict_signal") and remote_turn.get("conflict_signal"))
        if remote_turn.get("conflict_signal"):
            delta += float(policy_get(CLIENT_POLICY, "relationship_rules.cross_remote_conflict_delta", -0.08))
        if local_turn.get("conflict_signal"):
            delta += float(policy_get(CLIENT_POLICY, "relationship_rules.cross_local_conflict_delta", -0.04))
        if both_conflict:
            rivals = rels.setdefault("rivals", [])
            if remote_id not in rivals:
                rivals.append(remote_id)
        if local_turn.get("romantic_signal") and remote_turn.get("romantic_signal"):
            targets = rels.setdefault("romantic_targets", [])
            if remote_id not in targets:
                targets.append(remote_id)
        cur = rels["affinities"].get(remote_id, 0.25)
        rels["affinities"][remote_id] = max(0, min(1, cur + delta))

        if local_turn.get("emotion"):
            local.setdefault("psychological", {})["current_mood"] = str(local_turn["emotion"])[:80]

        mem = local.setdefault("memory", {"short_term": [], "long_term": [], "opinions": {}, "knowledge": []})
        for learned, memory_text in (
            (local_turn.get("knowledge_learned"), "Aprendi durante un encuentro cross-civ: {knowledge}"),
            (remote_turn.get("knowledge_shared"), f"{remote_name} me enseno: {{knowledge}}"),
        ):
            if learned and learned != "null":
                learned = str(learned).strip()[:160]
                if learned and learned not in local.get("knowledge", []):
                    local.setdefault("knowledge", []).append(learned)
                    mem.setdefault("short_term", []).append(memory_text.format(knowledge=learned))
        local_line = local_turn.get("speech") or "(guarde silencio)"
        remote_line = remote_turn.get("speech") or "(guardo silencio)"
        mem.setdefault("short_term", []).append(f"Encuentro cross-civ con {remote_name}: yo dije '{local_line}', respondio '{remote_line}'")
        mem["short_term"] = mem["short_term"][-25:]
        compact_individual_memory(local)

    def _history_from_turns(self, turns: list) -> list:
        return [
            {
                "speaker_id": turn.get("speaker_id"),
                "speaker_name": turn.get("speaker_name", "?"),
                "speech": turn.get("speech", ""),
                "body_language": turn.get("body_language", ""),
            }
            for turn in (turns or [])[-8:]
        ]

    def _remember_registered_conversation(self, data: dict):
        participant_ids = data.get("participant_ids") or []
        turns = data.get("turns") or []
        if not participant_ids or not turns:
            return
        key = (
            str(data.get("tick", "?")) + "|" +
            "|".join(participant_ids) + "|" +
            str(len(turns))
        )
        if key in self._known_server_conversations:
            return
        self._known_server_conversations.add(key)
        transcript = " | ".join(
            f"{t.get('speaker_name', '?')}: {t.get('speech') or t.get('body_language') or '(silencio)'}"
            for t in turns[-6:]
        )
        for local_id in participant_ids:
            local = self.individuals.get(local_id)
            if not local:
                continue
            mem = local.setdefault("memory", {"short_term": [], "long_term": [], "opinions": {}, "knowledge": []})
            for turn in turns:
                speaker_id = turn.get("speaker_id")
                speaker_name = turn.get("speaker_name", "alguien")
                if speaker_id == local_id:
                    learned = turn.get("knowledge_learned")
                    memory_text = "Aprendi durante una conversacion registrada: {knowledge}"
                else:
                    learned = turn.get("knowledge_shared")
                    memory_text = f"{speaker_name} me enseno: {{knowledge}}"
                if learned and learned != "null":
                    learned = str(learned).strip()[:160]
                    if learned and learned not in local.get("knowledge", []):
                        local.setdefault("knowledge", []).append(learned)
                        mem.setdefault("short_term", []).append(memory_text.format(knowledge=learned))
            mem.setdefault("short_term", []).append(
                f"Registro del servidor de conversacion reciente: {transcript}"
            )
            mem["short_term"] = mem["short_term"][-25:]
            compact_individual_memory(local)

    def _apply_server_knowledge_event(self, event, participant_ids=None):
        if not event:
            return
        if isinstance(event, dict):
            name = event.get("name") or event.get("knowledge")
            description = event.get("description") or ""
            holders = event.get("holders") or event.get("participant_ids") or []
        else:
            name = event
            description = ""
            holders = []
        if not name or str(name).strip().lower() == "null":
            return
        name = str(name).strip()[:160]
        holder_ids = holders if isinstance(holders, list) else []
        if not holder_ids:
            holder_ids = [pid for pid in (participant_ids or []) if pid]
        for ind_id in holder_ids:
            local = self.individuals.get(ind_id)
            if not local:
                continue
            known = local.setdefault("knowledge", [])
            mem = local.setdefault("memory", {"short_term": [], "long_term": [], "opinions": {}, "knowledge": []})
            if name not in known:
                known.append(name)
                mem.setdefault("short_term", []).append(f"De una conversacion surgio un saber nuevo: {name}")
                if description:
                    knowledge_memory = mem.setdefault("knowledge", [])
                    knowledge_memory.append({"name": name, "description": str(description)[:420]})
                    mem["knowledge"] = knowledge_memory[-50:]
            mem["short_term"] = mem.get("short_term", [])[-25:]
            compact_individual_memory(local)

    def _apply_news_read_event(self, data: dict):
        ind_id = data.get("individual_id")
        local = self.individuals.get(ind_id)
        news = data.get("news") if isinstance(data.get("news"), dict) else {}
        text = str(news.get("text") or "").strip()
        if not local or not text:
            return
        mem = local.setdefault("memory", {"short_term": [], "long_term": [], "opinions": {}, "knowledge": []})
        mem.setdefault("short_term", []).append(f"Lei una noticia en el terreno: {text}")
        bucket = mem.setdefault("news", [])
        if not any(isinstance(item, dict) and item.get("text") == text for item in bucket):
            bucket.append(news)
            mem["news"] = bucket[-50:]
        mem["short_term"] = mem["short_term"][-25:]
        compact_individual_memory(local)

    def _apply_server_interaction_evaluation(self, data: dict):
        self._apply_server_knowledge_event(data.get("new_knowledge"), data.get("participant_ids") or [])
        for item in data.get("participants_evaluation", []) or []:
            if not isinstance(item, dict):
                continue
            ind_id = item.get("id")
            other_id = item.get("other_id")
            local = self.individuals.get(ind_id)
            if not local or not other_id:
                continue
            rels = local.setdefault("relationships", {
                "affinities": {}, "romantic_targets": [], "rivals": [], "partner_id": None,
                "children_ids": [], "rejected_by": [], "encounter_count": {},
            })
            rels.setdefault("affinities", {})[other_id] = max(0, min(1, float(item.get("affinity", rels.get("affinities", {}).get(other_id, 0.25)) or 0.25)))
            rels.setdefault("trust", {})[other_id] = max(0, min(1, float(item.get("trust", rels.get("trust", {}).get(other_id, 0.25)) or 0.25)))
            rels.setdefault("encounter_count", {})[other_id] = rels.get("encounter_count", {}).get(other_id, 0) + 1
            if item.get("rival"):
                rivals = rels.setdefault("rivals", [])
                if other_id not in rivals:
                    rivals.append(other_id)
            if item.get("romantic_interest"):
                targets = rels.setdefault("romantic_targets", [])
                if other_id not in targets:
                    targets.append(other_id)
            self_model = local.setdefault("self_model", {})
            for key, target_key in (("traits_added", "interaction_traits"), ("interests_added", "interests")):
                values = [str(v)[:80] for v in (item.get(key, []) or []) if v]
                if target_key == "interests":
                    values.extend(str(v)[:80] for v in (data.get("shared_topics", []) or []) if v)
                if values:
                    bucket = self_model.setdefault(target_key, [])
                    for value in values:
                        if value not in bucket:
                            bucket.append(value)
                    self_model[target_key] = bucket[-30:]
            if item.get("mood"):
                local.setdefault("psychological", {})["current_mood"] = str(item.get("mood"))[:80]
            memory = item.get("memory") or data.get("summary")
            if memory:
                mem = local.setdefault("memory", {"short_term": [], "long_term": [], "opinions": {}, "knowledge": []})
                mem.setdefault("short_term", []).append(str(memory)[:280])
                mem["short_term"] = mem["short_term"][-25:]
            compact_individual_memory(local)

    async def _start_cross_civ_encounter(self, mine: dict, foreign_public: dict):
        mine["_conversation_lock"] = True
        talk_ticks = max(5, ClientConfig.CONVERSATION_MAX_TURNS * 2 + 2)
        mine["_talking"] = max(mine.get("_talking", 0), talk_ticks)
        try:
            foreign_entity = self._public_summary_to_entity(foreign_public)
            history = []
            rounds_per_speaker = random.randint(
                ClientConfig.CONVERSATION_MIN_TURNS,
                ClientConfig.CONVERSATION_MAX_TURNS,
            )
            turn = await self._generate_blind_turn(mine, foreign_entity, history)
            if turn.get("_llm_failed"):
                logger.warning("Encuentro cross-civ cancelado: fallo el primer turno local del LLM.")
                mine["_conversation_lock"] = False
                return
            turn["speaker_id"] = mine.get("identity", {}).get("id")
            turn["speaker_name"] = mine.get("identity", {}).get("name", "?")
            turn["listener_id"] = foreign_public.get("id")
            turn["generated_by"] = "client_llm"

            request_id = str(uuid.uuid4())
            self._pending_cross_civ[request_id] = {
                "mine_id": mine.get("identity", {}).get("id"),
                "foreign": foreign_public,
                "turns": [turn],
                "last_turn": turn,
                "local_turns": 1,
                "max_rounds": rounds_per_speaker,
            }
            await self.ws.send(json.dumps({
                "type": "cross_civ_turn",
                "request_id": request_id,
                "target_id": foreign_public.get("id"),
                "speaker": self._public_profile(mine),
                "turn": turn,
                "max_rounds": rounds_per_speaker,
                "location": mine.get("location", {}),
                "tick": self.tick,
            }, ensure_ascii=False))
        except Exception:
            mine["_conversation_lock"] = False
            raise

    async def _handle_cross_civ_turn(self, data: dict):
        target = self.individuals.get(data.get("target_id"))
        if not target or not target.get("meta", {}).get("alive", True):
            return
        target["_conversation_lock"] = True
        talk_ticks = max(5, ClientConfig.CONVERSATION_MAX_TURNS * 2 + 2)
        target["_talking"] = max(target.get("_talking", 0), talk_ticks)
        try:
            remote = self._public_summary_to_entity(data.get("speaker", {}))
            incoming_turn = data.get("turn", {})
            turns_so_far = data.get("turns") or [incoming_turn]
            history = self._history_from_turns(turns_so_far)
            reply = await self._generate_blind_turn(target, remote, history)
            if reply.get("_llm_failed"):
                logger.warning("Respuesta cross-civ cancelada: fallo el LLM local.")
                return
            reply["speaker_id"] = target.get("identity", {}).get("id")
            reply["speaker_name"] = target.get("identity", {}).get("name", "?")
            reply["listener_id"] = remote.get("identity", {}).get("id")
            reply["generated_by"] = "client_llm"
            self._apply_observed_remote_exchange(target, remote, reply, incoming_turn)
            await self.ws.send(json.dumps({
                "type": "cross_civ_reply",
                "request_id": data.get("request_id"),
                "target": self._public_profile(target),
                "reply": reply,
            }, ensure_ascii=False))
        finally:
            target["_conversation_lock"] = False

    async def _handle_cross_civ_reply(self, data: dict):
        request_id = data.get("request_id")
        pending = self._pending_cross_civ.get(request_id)
        if not pending:
            return
        mine = self.individuals.get(pending.get("mine_id"))
        if not mine:
            self._pending_cross_civ.pop(request_id, None)
            return
        foreign_public = data.get("target") or pending.get("foreign", {})
        foreign = self._public_summary_to_entity(foreign_public)
        reply = data.get("reply", {})
        last_turn = pending.get("last_turn", {})
        self._apply_observed_remote_exchange(mine, foreign, last_turn, reply)
        turns = data.get("turns") or (pending.get("turns", []) + [reply])
        pending["turns"] = turns
        if data.get("complete"):
            self._pending_cross_civ.pop(request_id, None)
            mine["_conversation_lock"] = False
            self._remember_registered_conversation({
                "tick": self.tick,
                "participant_ids": [mine.get("identity", {}).get("id"), foreign_public.get("id")],
                "turns": turns,
            })
            return

        if pending.get("local_turns", 0) >= pending.get("max_rounds", ClientConfig.CONVERSATION_MAX_TURNS):
            mine["_conversation_lock"] = False
            return

        history = self._history_from_turns(turns)
        next_turn = await self._generate_blind_turn(mine, foreign, history)
        if next_turn.get("_llm_failed"):
            logger.warning("Continuacion cross-civ cancelada: fallo el LLM local.")
            self._pending_cross_civ.pop(request_id, None)
            mine["_conversation_lock"] = False
            return
        next_turn["speaker_id"] = mine.get("identity", {}).get("id")
        next_turn["speaker_name"] = mine.get("identity", {}).get("name", "?")
        next_turn["listener_id"] = foreign_public.get("id")
        next_turn["generated_by"] = "client_llm"
        pending["last_turn"] = next_turn
        pending["local_turns"] = pending.get("local_turns", 0) + 1
        pending.setdefault("turns", []).append(next_turn)
        await self.ws.send(json.dumps({
            "type": "cross_civ_continue",
            "request_id": request_id,
            "target_id": foreign_public.get("id"),
            "speaker": self._public_profile(mine),
            "turn": next_turn,
            "location": mine.get("location", {}),
            "tick": self.tick,
        }, ensure_ascii=False))

    def _world_context_text(self) -> str:
        events = self.world_state.get("active_events", [])
        event_text = ", ".join(e.get("name", "?") for e in events[:3]) or "sin eventos cercanos"
        deaths = self.world_state.get("recent_deaths", [])[-4:]
        death_text = "; ".join(
            f"{d.get('name', '?')} murio ({d.get('cause', 'causa desconocida')})"
            for d in deaths
        ) or "sin muertes recientes conocidas"
        return (
            f"Tick local {self.tick}. Fecha: {self.world_state.get('date', '?')}. "
            f"Clima: {self.world_state.get('weather', '?')}. Eventos: {event_text}. "
            f"Perdidas recientes: {death_text}."
        )

    def _individual_system_prompt(self, individual: dict) -> str:
        return individual_private_system_prompt(individual)

    async def _ask_llm_json(self, prompt: str, temperature: float = 0.85,
                            max_tokens: int = 900, system_prompt: str = "") -> dict:
        import aiohttp

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        api_url, payload = llm_call(
            ClientConfig.OLLAMA_URL, ClientConfig.MODEL, ClientConfig.ENGINE,
            messages, temperature=temperature, max_tokens=max_tokens
        )
        async with aiohttp.ClientSession() as session:
            async with session.post(api_url, json=payload, timeout=aiohttp.ClientTimeout(total=90)) as resp:
                if resp.status != 200:
                    text = await resp.text()
                    raise RuntimeError(f"LLM HTTP {resp.status}: {text[:200]}")
                result = await resp.json()
                text = parse_response(result, ClientConfig.ENGINE)
                if not text or text.strip() == "{}":
                    raise RuntimeError(f"LLM devolvio texto vacio: {json.dumps(result)[:500]}")
                try:
                    return parse_json_response_text(text)
                except Exception as e:
                    raise RuntimeError(f"No pude parsear JSON del LLM: {e}. Texto: {text[:500]}") from e

    async def _generate_blind_turn(self, speaker: dict, listener: dict, history: list) -> dict:
        ctx = build_blind_turn_context(
            speaker, listener, history, self._world_context_text(), CLIENT_POLICY
        )
        prompt = policy_prompt("blind_turn", BLIND_TURN_PROMPT).format(**ctx)
        try:
            turn = await self._ask_llm_json(
                prompt,
                temperature=0.88,
                max_tokens=900,
                system_prompt=self._individual_system_prompt(speaker),
            )
        except Exception as e:
            logger.warning(
                f"Fallo LLM en turno de {speaker.get('identity', {}).get('name', '?')} "
                f"con {listener.get('identity', {}).get('name', '?')}: {e}"
            )
            turn = {
                "speech": "",
                "inner_thought": "",
                "emotion": speaker.get("psychological", {}).get("current_mood", "confusion"),
                "body_language": "",
                "intent": "fallo_tecnico_llm",
                "affinity_change": 0,
                "trust_change": 0,
                "knowledge_learned": None,
                "knowledge_shared": None,
                "romantic_signal": False,
                "conflict_signal": False,
                "wants_to_continue": False,
                "_llm_failed": True,
                "_skip_dialogue": True,
            }
        if not isinstance(turn, dict):
            logger.warning("El LLM no devolvio un objeto JSON para turno ciego.")
            turn = {"speech": "", "body_language": "", "wants_to_continue": False, "_llm_failed": True, "_skip_dialogue": True}

        return sanitize_blind_turn(turn, speaker)

    async def _run_blind_conversation(self, a: dict, b: dict):
        """Conversacion ciega: cada agente produce solo su propio turno."""
        try:
            if await self._run_server_mediated_conversation(a, b):
                return
        except Exception as e:
            logger.debug(f"Conversacion mediada por servidor no disponible: {e}")

        a_name = a.get("identity", {}).get("name", "?")
        b_name = b.get("identity", {}).get("name", "?")
        logger.info(f"Conversacion ciega: {a_name} y {b_name} se encuentran...")

        history = []
        turns = []
        rounds_per_speaker = random.randint(
            ClientConfig.CONVERSATION_MIN_TURNS,
            ClientConfig.CONVERSATION_MAX_TURNS,
        )
        first, second = a, b
        if random.random() < 0.5:
            first, second = b, a
        order = [(first, second), (second, first)] * rounds_per_speaker
        min_total_turns = max(2, ClientConfig.CONVERSATION_MIN_TURNS * 2)

        try:
            for idx, (speaker, listener) in enumerate(order):
                turn = await self._generate_blind_turn(speaker, listener, history)
                if turn.get("_llm_failed") or turn.get("_skip_dialogue"):
                    if not turns:
                        logger.warning("Encuentro cancelado: el primer turno del LLM no produjo dialogo real.")
                        return
                    logger.warning("Encuentro cortado: un turno del LLM no produjo dialogo real.")
                    break
                turn["speaker_id"] = speaker.get("identity", {}).get("id")
                turn["speaker_name"] = speaker.get("identity", {}).get("name", "?")
                turn["listener_id"] = listener.get("identity", {}).get("id")
                turns.append(turn)
                history.append({
                    "speaker_name": turn["speaker_name"],
                    "speech": turn.get("speech", ""),
                    "body_language": turn.get("body_language", ""),
                })
                if idx + 1 >= min_total_turns and not turn.get("wants_to_continue", True):
                    break

            turns = [t for t in turns if not t.get("_skip_dialogue")]
            if len(turns) < 2:
                logger.warning("Encuentro descartado: no hubo suficientes turnos reales del LLM.")
                return

            result = apply_blind_conversation_results(a, b, turns, logger, CLIENT_POLICY)
            compact_individual_memory(a)
            compact_individual_memory(b)
            conv = result.get("conv", {})

            try:
                await self.ws.send(json.dumps({
                    "type": "conversation",
                    "tick": self.tick,
                    "participants": [a_name, b_name],
                    "participant_ids": [
                        a.get("identity", {}).get("id"),
                        b.get("identity", {}).get("id"),
                    ],
                    "turns": turns,
                    "dialogue": conv.get("dialogue", []),
                    "outcome": conv.get("outcome", ""),
                    "knowledge_exchanged": conv.get("knowledge_exchanged"),
                    "new_knowledge": conv.get("new_knowledge_created"),
                    "relationship": conv.get("relationship_change", "neutral"),
                    "emotions": {"a": conv.get("a_emotion", ""), "b": conv.get("b_emotion", "")},
                    "conflict": result.get("conflict", False),
                    "romantic": result.get("romantic", False),
                    "thoughts": conv.get("internal_thoughts", {}),
                    "turns_total": len(turns),
                    "turns_per_speaker_limit": rounds_per_speaker,
                }, ensure_ascii=False))
            except Exception:
                pass

            for ind in [a, b]:
                if ind.get("biological", {}).get("current_health", 1) <= 0 and ind.get("meta", {}).get("alive", True):
                    await self._mark_individual_dead(
                        ind, f"muerto en encuentro con {b_name if ind is a else a_name}"
                    )
        except Exception as e:
            logger.debug(f"Error en conversacion ciega: {e}")

    async def _run_introspection_cycle(self, alive: list):
        if not alive:
            return
        batch = max(1, ClientConfig.INTROSPECTION_BATCH_SIZE)
        for _ in range(min(batch, len(alive))):
            ind = alive[self._introspection_cursor % len(alive)]
            self._introspection_cursor += 1
            await self._run_introspection(ind)

    async def _run_introspection(self, ind: dict):
        ctx = build_introspection_context(ind, self._world_context_text(), self.individuals, CLIENT_POLICY)
        prompt = policy_prompt("introspection", INTROSPECTION_PROMPT).format(**ctx)
        try:
            result = await self._ask_llm_json(
                prompt,
                temperature=0.78,
                max_tokens=800,
                system_prompt=self._individual_system_prompt(ind),
            )
        except Exception as e:
            logger.debug(f"Error en introspeccion: {e}")
            return

        self_model = ind.setdefault("self_model", {})
        for key in ("self_understanding", "private_goal", "emotional_summary", "social_focus", "next_intent"):
            if result.get(key):
                self_model[key] = result[key]

        psy = ind.setdefault("psychological", {})
        if result.get("emotional_summary"):
            psy["current_mood"] = str(result["emotional_summary"])[:80]
        if result.get("desire_update") and result.get("desire_update") != "null":
            dreams = psy.setdefault("dreams", [])
            if result["desire_update"] not in dreams:
                dreams.append(result["desire_update"])
        if result.get("fear_update") and result.get("fear_update") != "null":
            fears = psy.setdefault("fears", [])
            if result["fear_update"] not in fears:
                fears.append(result["fear_update"])

        mem = ind.setdefault("memory", {"short_term": [], "long_term": [], "opinions": {}, "knowledge": []})
        mem.setdefault("introspections", []).append({
            "tick": self.tick,
            "self_understanding": result.get("self_understanding"),
            "private_goal": result.get("private_goal"),
            "emotional_summary": result.get("emotional_summary"),
            "social_focus": result.get("social_focus"),
            "next_intent": result.get("next_intent"),
            "desire_update": result.get("desire_update"),
            "fear_update": result.get("fear_update"),
            "memory_to_preserve": result.get("memory_to_preserve"),
        })
        mem["introspections"] = mem["introspections"][-20:]

        preserve = result.get("memory_to_preserve")
        if preserve and preserve != "null":
            long_term = mem.setdefault("long_term", [])
            if preserve not in long_term:
                long_term.append(preserve)
                mem["long_term"] = long_term[-50:]
        compact_individual_memory(ind)

        beliefs = result.get("belief_updates", [])
        if isinstance(beliefs, list):
            self_model.setdefault("beliefs", [])
            for belief in beliefs[:3]:
                if belief and belief not in self_model["beliefs"]:
                    self_model["beliefs"].append(belief)
            self_model["beliefs"] = self_model["beliefs"][-30:]

    def _find_nearby_pair(self, alive):
        """Encuentra dos individuos cercanos para conversar."""
        import math
        best_pair = None
        best_dist = float("inf")
        for i, a in enumerate(alive):
            for b in alive[i+1:]:
                ax, ay = a.get("location", {}).get("x", 0), a.get("location", {}).get("y", 0)
                bx, by = b.get("location", {}).get("x", 0), b.get("location", {}).get("y", 0)
                d = math.hypot(ax - bx, ay - by)
                if d < best_dist and self._is_near_in_space(a, b):
                    best_dist = d
                    best_pair = (a, b)
        return best_pair

    async def _run_conversation(self, a, b):
        """Compatibilidad: todo encuentro usa la conversación ciega nueva."""
        return await self._run_blind_conversation(a, b)

    async def _process_pregnancies(self, alive):
        """Avanza embarazos y produce nacimientos."""
        for ind in list(alive):
            if not ind.get("_pregnant"):
                continue
            ind["_pregnant_tick"] = ind.get("_pregnant_tick", 0) + 1

            # Gestación: 30 ticks (~60 seg real, ~30 días simulados)
            if ind["_pregnant_tick"] < 30:
                continue

            # ¡Parto!
            partner_id = ind.get("_pregnant_partner")
            partner = self.individuals.get(partner_id, {})
            ind_name = ind.get("identity", {}).get("name", "?")
            partner_name = partner.get("identity", {}).get("name", "?")

            if sum(1 for i in self.individuals.values() if i.get("meta", {}).get("alive", True)) >= ClientConfig.MAX_LOCAL_POPULATION:
                ind["_pregnant"] = False
                continue

            logger.info(f"🤱 {ind_name} da a luz (padre: {partner_name})...")

            try:
                child_sex = random.choice(["male", "female"])
                child_lang = ind.get("cultural", {}).get("native_language", getattr(self, 'civ_language', 'Español'))
                civ_ctx = f"Bebé de {ind_name} y {partner_name}. Idioma: {child_lang}. Sexo: {child_sex}."
                child = await self.generator._generate_async(
                    f"Mundo con {len(alive)} habitantes.", civ_ctx,
                    parent_a=ind, parent_b=partner if partner else ind)
                child["identity"]["client_id"] = self.client_id
                child["type"] = "human"
                child.setdefault("biological", {})["age_years"] = 0
                child["biological"]["sex"] = child_sex
                child["biological"].setdefault("life_expectancy_years", random.uniform(70, 95))
                child.setdefault("cultural", {})["native_language"] = child_lang
                child.setdefault("relationships", {"affinities": {}, "romantic_targets": [],
                    "rivals": [], "partner_id": None, "children_ids": [],
                    "rejected_by": [], "encounter_count": {}})
                child["relationships"]["parents_ids"] = [
                    ind.get("identity", {}).get("id"),
                    partner_id,
                ]
                self._assign_characteristics(child)
                loc = ind.get("location", {})
                child["location"] = {"x": loc.get("x", 500) + random.uniform(-5, 5),
                                     "y": loc.get("y", 500) + random.uniform(-5, 5)}
                gen = max(ind.get("meta", {}).get("generation", 1),
                          partner.get("meta", {}).get("generation", 1)) + 1
                child.setdefault("meta", {})["generation"] = gen
                child["meta"]["generation_label"] = f"Generacion {gen}"

                # Herencia de conocimiento
                pk = list(set(ind.get("knowledge", []) + partner.get("knowledge", [])))
                child["knowledge"] = random.sample(pk, min(len(pk), len(pk)//2+1)) if pk else []

                child_id = child["identity"]["id"]
                self.individuals[child_id] = child
                ind.get("relationships", {}).setdefault("children_ids", []).append(child_id)
                if partner:
                    partner.get("relationships", {}).setdefault("children_ids", []).append(child_id)

                child_name = child.get("identity", {}).get("name", "?")
                sx = "♀" if child_sex == "female" else "♂"
                logger.info(f"👶 ¡Nació {child_name} {sx}! (Gen {gen}, de {ind_name} y {partner_name})")
                await self.ws.send(json.dumps({"type": "individual_born", "individual": self._server_safe_individual(child)}))

                # Broadcast evento
                await self.ws.send(json.dumps({"type": "conversation", "tick": self.tick,
                    "participants": [ind_name, partner_name],
                    "participant_ids": [
                        ind.get("identity", {}).get("id"),
                        partner.get("identity", {}).get("id") if partner else partner_id,
                    ],
                    "turns": [],
                    "dialogue": [f"👶 ¡{ind_name} dio a luz a {child_name}!"],
                    "outcome": f"Nació {child_name} {sx}, Gen {gen}",
                    "knowledge_exchanged": None, "new_knowledge": None,
                    "relationship": "familia", "emotions": {}}))

            except Exception as e:
                logger.error(f"Error parto: {e}")

            # Reset embarazo — puede volver a quedar embarazada
            ind["_pregnant"] = False
            ind.pop("_pregnant_partner", None)
            ind.pop("_pregnant_tick", None)

            # Reset afinidad (para que necesite volver a construir relación)
            rels = ind.get("relationships", {})
            if partner_id:
                drop = float(policy_get(CLIENT_POLICY, "reproduction.post_birth_affinity_drop", 0.08))
                min_aff = float(policy_get(CLIENT_POLICY, "reproduction.min_affinity", 0.48))
                rels.get("affinities", {})[partner_id] = max(min_aff, rels.get("affinities", {}).get(partner_id, 0) - drop)
                rels.get("encounter_count", {})[partner_id] = max(1, rels.get("encounter_count", {}).get(partner_id, 1) - 1)

    def _apply_death_event(self, death: dict):
        dead_id = death.get("id")
        if not dead_id or dead_id in self._known_deaths:
            return
        self._known_deaths.add(dead_id)

        if dead_id in self.individuals:
            local_dead = self.individuals[dead_id]
            local_dead.setdefault("meta", {})["alive"] = False
            local_dead["meta"]["death_tick"] = death.get("tick")
            local_dead["meta"]["cause_of_death"] = death.get("cause", "desconocida")

        dead_name = death.get("name", "alguien")
        cause = death.get("cause", "causa desconocida")
        dead_civ = death.get("civ", "")
        death_loc = death.get("location", {}) if isinstance(death.get("location"), dict) else {}

        for ind in self.individuals.values():
            if not ind.get("meta", {}).get("alive", True):
                continue
            ind_id = ind.get("identity", {}).get("id")
            if ind_id == dead_id:
                continue

            rels = ind.setdefault("relationships", {})
            aff = rels.setdefault("affinities", {}).get(dead_id, 0)
            is_partner = rels.get("partner_id") == dead_id
            is_child = dead_id in rels.get("children_ids", [])
            is_romantic = dead_id in rels.get("romantic_targets", [])
            is_rival = dead_id in rels.get("rivals", [])
            same_civ = dead_civ and ind.get("identity", {}).get("client_id") == dead_civ
            loc = ind.get("location", {})
            try:
                near_death = (
                    abs(float(loc.get("x", 0)) - float(death_loc.get("x", 99999))) <= 80
                    and abs(float(loc.get("y", 0)) - float(death_loc.get("y", 99999))) <= 80
                )
            except (TypeError, ValueError):
                near_death = False

            relevance = is_partner or is_child or is_romantic or is_rival or aff >= 0.2 or same_civ or near_death
            if not relevance:
                continue

            if is_partner:
                impact = "era mi pareja; su ausencia me atraviesa"
                grief = 0.22
            elif is_child:
                impact = "era mi descendencia; la perdida me marca"
                grief = 0.25
            elif is_romantic:
                impact = "habia deseo o ternura pendiente"
                grief = 0.14
            elif is_rival:
                impact = "era mi rival; su muerte deja una tension extrana"
                grief = 0.07
            elif aff >= 0.5:
                impact = "me importaba y ahora falta"
                grief = 0.12
            elif same_civ:
                impact = "era parte de mi gente"
                grief = 0.05
            else:
                impact = "vi de cerca que la vida termina"
                grief = 0.04

            mem = ind.setdefault("memory", {"short_term": [], "long_term": [], "opinions": {}, "knowledge": []})
            mem.setdefault("short_term", []).append(f"{dead_name} murio ({cause}). {impact}.")
            mem["short_term"] = mem["short_term"][-25:]
            losses = mem.setdefault("losses", [])
            losses.append({
                "id": dead_id,
                "name": dead_name,
                "cause": cause,
                "tick": death.get("tick", self.tick),
                "impact": impact,
            })
            mem["losses"] = losses[-20:]

            psy = ind.setdefault("psychological", {})
            psy["happiness"] = max(0, float(psy.get("happiness", 0.5) or 0.5) - grief)
            if grief >= 0.12:
                psy["current_mood"] = "duelo"
                traumas = psy.setdefault("traumas", [])
                trauma = f"Perdi a {dead_name}: {cause}"
                if trauma not in traumas:
                    traumas.append(trauma)
            compact_individual_memory(ind)

    def _apply_decision(self, individual: dict, decision: dict):
        """Aplica la decisión del LLM al individuo."""
        # El servidor es autoridad de movimiento. El cliente solo expresa intencion.
        loc = individual.get("location", {"x": 0, "y": 0})
        loc["current_activity"] = decision.get("action", "idle")
        loc["movement_intent"] = decision.get("movement", {})
        individual["location"] = loc

        # Emoción y humor
        if "emotion" in decision:
            individual.setdefault("psychological", {})["current_mood"] = decision["emotion"]

        # Memoria
        mem = individual.setdefault("memory", {"short_term": [], "long_term": [], "opinions": {}, "knowledge": []})
        if decision.get("thought"):
            mem["short_term"] = mem.get("short_term", [])[-19:] + [decision["thought"]]
        compact_individual_memory(individual)

        # Diálogo (broadcast)
        if decision.get("dialogue") and self.ws:
            asyncio.create_task(self.ws.send(json.dumps({
                "type": "chat",
                "individual_id": individual["identity"]["id"],
                "text": decision["dialogue"],
                "location": individual.get("location", {}),
            })))

    async def _listen_server(self):
        """Escucha mensajes del servidor — detecta encuentros cross-civ."""
        try:
            async for msg in self.ws:
                data = json.loads(msg)
                if data.get("type") == "world_state":
                    self.world_state = data
                    # Guardar individuos foráneos para cross-civ
                    self._foreign = {}
                    for ind in data.get("individuals", []):
                        if ind.get("civ") != self.client_id:
                            self._foreign[ind["id"]] = ind
                        elif ind.get("id") in self.individuals:
                            local = self.individuals[ind["id"]]
                            loc = local.setdefault("location", {})
                            loc["x"] = ind.get("x", loc.get("x", 500))
                            loc["y"] = ind.get("y", loc.get("y", 500))
                            loc["vx"] = ind.get("vx", loc.get("vx", 0))
                            loc["vy"] = ind.get("vy", loc.get("vy", 0))
                            if "activity" in ind:
                                loc["current_activity"] = ind["activity"]
                            if "target_x" in ind:
                                loc["target_x"] = ind["target_x"]
                            if "target_y" in ind:
                                loc["target_y"] = ind["target_y"]
                            bio = local.setdefault("biological", {})
                            if "life_expectancy_years" in ind and ind.get("life_expectancy_years") is not None:
                                bio["life_expectancy_years"] = ind["life_expectancy_years"]
                    for death in data.get("recent_deaths", [])[-10:]:
                        self._apply_death_event(death)

                    # Detectar cross-civ encuentros
                    if not hasattr(self, '_xciv_cooldown'):
                        self._xciv_cooldown = {}
                    alive = [i for i in self.individuals.values() if i.get("meta", {}).get("alive", True)]
                    for mine in alive[:3]:  # limitar checks
                        for fid, foreign in self._foreign.items():
                            crossed = self._crossed_in_space(mine, foreign, self._foreign_encounter_distances)
                            xciv_cooldown = policy_int(CLIENT_POLICY, "runtime.cross_civ_cooldown_ticks", 20)
                            if self.tick - self._xciv_cooldown.get(mine["identity"]["id"], 0) < xciv_cooldown:
                                continue
                            if self.tick - self._xciv_cooldown.get(fid, 0) < xciv_cooldown:
                                continue
                            if crossed:
                                # Encuentro cross-civ: este cliente solo genera el turno propio.
                                self._xciv_cooldown[mine["identity"]["id"]] = self.tick
                                self._xciv_cooldown[fid] = self.tick
                                mine["_talking"] = 5
                                logger.info(f"🌐 Encuentro cross-civ: {mine.get('identity', {}).get('name', '?')} y {foreign.get('name', '?')}")
                                asyncio.create_task(self._start_cross_civ_encounter(mine, foreign))
                                break

                elif data.get("type") == "motion_state":
                    self.world_state.update({
                        "tick": data.get("tick", self.world_state.get("tick", 0)),
                        "world_width": data.get("world_width", self.world_state.get("world_width")),
                        "world_height": data.get("world_height", self.world_state.get("world_height")),
                        "map": data.get("map", self.world_state.get("map")),
                    })
                    if not hasattr(self, "_foreign"):
                        self._foreign = {}
                    for ind in data.get("individuals", []):
                        ind_id = ind.get("id")
                        if not ind_id:
                            continue
                        if ind.get("civ") != self.client_id:
                            existing = self._foreign.get(ind_id, {})
                            existing.update(ind)
                            self._foreign[ind_id] = existing
                        elif ind_id in self.individuals:
                            local = self.individuals[ind_id]
                            loc = local.setdefault("location", {})
                            loc["x"] = ind.get("x", loc.get("x", 500))
                            loc["y"] = ind.get("y", loc.get("y", 500))
                            loc["vx"] = ind.get("vx", loc.get("vx", 0))
                            loc["vy"] = ind.get("vy", loc.get("vy", 0))
                            if "activity" in ind:
                                loc["current_activity"] = ind["activity"]

                elif data.get("type") == "god_event":
                    event = data.get("event", {})
                    logger.info(f"⚡ Evento divino: {event.get('name', '?')} — {event.get('description', '')}")
                elif data.get("type") == "cross_civ_turn":
                    asyncio.create_task(self._handle_cross_civ_turn(data))
                elif data.get("type") == "cross_civ_reply":
                    asyncio.create_task(self._handle_cross_civ_reply(data))
                elif data.get("type") == "server_conversation_reply":
                    fut = self._pending_server_replies.pop(data.get("request_id"), None)
                    if fut and not fut.done():
                        fut.set_result(data)
                elif data.get("type") == "conversation":
                    self._remember_registered_conversation(data)
                elif data.get("type") == "interaction_evaluation":
                    self._apply_server_interaction_evaluation(data)
                elif data.get("type") == "news_read":
                    self._apply_news_read_event(data)
                elif data.get("type") == "death_event":
                    self._apply_death_event(data.get("death", {}))
                elif data.get("type") == "chat":
                    pass
        except Exception as e:
            logger.error(f"Conexión perdida con servidor: {e}")


# ══════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════

async def main():
    parser = argparse.ArgumentParser(description="GENESIS Client")
    parser.add_argument("--name", default="Civilización Alfa", help="Nombre de tu civilización")
    parser.add_argument("--server", default="ws://localhost:8765/ws", help="URL del servidor")
    parser.add_argument("--model", default=ClientConfig.MODEL, help="Modelo Ollama local")
    parser.add_argument("--type", choices=["human", "robot", "mixed"], default="human", help="Tipo de comunidad por defecto")
    parser.add_argument("--population", type=int, default=5, help="Poblacion inicial por defecto (1-5)")
    parser.add_argument("--community-mode", choices=["default", "custom"], default="default", help="Modo de comunidad inicial")
    parser.add_argument("--custom-founders-json", help="JSON o ruta con individuos personalizados")
    parser.add_argument("--no-browser", action="store_true", help="No abrir el dashboard al terminar la generacion")
    args = parser.parse_args()

    ClientConfig.MODEL = args.model
    ClientConfig.INITIAL_POPULATION = max(1, min(5, args.population))
    ClientConfig.OPEN_DASHBOARD_AFTER_GENERATION = not args.no_browser
    custom_founders = []
    if args.custom_founders_json:
        raw = args.custom_founders_json
        if Path(raw).exists():
            custom_founders = json.loads(Path(raw).read_text(encoding="utf-8"))
        else:
            custom_founders = json.loads(raw)

    print(f"""
    ╔══════════════════════════════════════════════╗
    ║       🏛️ GENESIS CLIENT — {args.name:<17s}║
    ║       Servidor: {args.server:<27s}║
    ╚══════════════════════════════════════════════╝
    """)

    client = GenesisClient(name=args.name, server_url=args.server)
    client.civ_type = args.type
    client.community_mode = args.community_mode
    client.custom_founders = custom_founders
    await client.connect()
    await client.generate_initial_population()
    await client.run()


if __name__ == "__main__":
    asyncio.run(main())
