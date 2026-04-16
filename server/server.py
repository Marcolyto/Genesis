"""
GENESIS Server — Motor del mundo con Dios LLM.

Ejecutar en la máquina con RTX 4090.
Requiere: Ollama con llama3.1:70b-instruct-q4_K_M

Uso:
    pip install fastapi uvicorn websockets ollama aiosqlite --break-system-packages
    ollama pull llama3.1:70b-instruct-q4_K_M
    python server.py
"""

import asyncio
import json
import time
import uuid
import random
import math
import logging
import io
import zipfile
import html
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass, field, asdict
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
import uvicorn
import aiosqlite

# Local imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from prompts.god_prompts import GodMind, build_civilization_summary, build_notable_individuals
from prompts.observer_prompts import ObserverMind
from shared.individual_schema import (
    Individual,
    BLIND_TURN_PROMPT,
    apply_blind_conversation_results,
    build_blind_turn_context,
    is_real_dialogue_turn as schema_is_real_dialogue_turn,
    scrub_individual_generated_artifacts,
    sanitize_blind_turn,
)
from shared.llm_client import create_llm
from shared.policy import load_policy, policy_get, policy_int, policy_list, policy_num, scrub_policy_for_client

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("genesis")


# ══════════════════════════════════════════════════════════════════════════
# CONFIGURACIÓN
# ══════════════════════════════════════════════════════════════════════════

class Config:
    TICK_INTERVAL = 2.0
    MOTION_INTERVAL = 0.05
    MOTION_BROADCAST_INTERVAL = 0.5
    STATE_BROADCAST_INTERVAL = 5.0
    GOD_INTERVAL = 60              # Dios actua cada 120 seg
    OBSERVER_INTERVAL = 60
    WORLD_SIZE = 1000.0
    MAX_POPULATION = 5000
    DB_PATH = "world.db"
    ENGINE = "lmstudio"            # "ollama" | "lmstudio"
    GOD_MODEL = ""                 # vacío = modelo cargado en LM Studio
    OBSERVER_MODEL = ""
    OLLAMA_URL = "http://localhost:1234"  # LM Studio por defecto
    HOST = "0.0.0.0"
    PORT = 8765
    SEASONS = ["primavera", "verano", "otoño", "invierno"]
    TICKS_PER_DAY = 24
    DAYS_PER_SEASON = 90
    REPORTS_DIR = str(Path(__file__).resolve().parent.parent / "reports")
    MAX_CLIENTS = 500
    PUBLIC_IP = ""
    LOCAL_IP = "127.0.0.1"
    PUBLIC_HTTP_URL = ""
    PUBLIC_WS_URL = ""
    LOCAL_HTTP_URL = ""
    LOCAL_WS_URL = ""
    ENABLE_LLM = True
    HISTORY_SUMMARY_INTERVAL = 20
    POLICY_PATH = str(Path(__file__).resolve().parent / "genesis_policy.json")
    NATURAL_EVENTS = []


# ══════════════════════════════════════════════════════════════════════════
# ESTADO DEL MUNDO
# ══════════════════════════════════════════════════════════════════════════

@dataclass
class WorldEvent:
    id: str
    name: str
    event_type: str
    description: str
    severity: float
    location: dict
    duration_remaining: int
    source: str  # "god" | "natural" | "player"
    data: dict = field(default_factory=dict)


@dataclass
class WorldState:
    tick: int = 0
    day: int = 0
    season_index: int = 0
    year: int = 1
    weather: str = "despejado"
    temperature: float = 20.0
    active_events: List[WorldEvent] = field(default_factory=list)
    resources: Dict[str, float] = field(default_factory=lambda: {
        "agua": 80.0, "comida": 70.0, "madera": 60.0,
        "piedra": 50.0, "hierro": 20.0, "oro": 5.0,
    })
    history: List[dict] = field(default_factory=list)

    @property
    def season(self) -> str:
        return Config.SEASONS[self.season_index % 4]

    @property
    def date_str(self) -> str:
        return f"Año {self.year}, Día {self.day}, {self.season}"

    def advance_tick(self):
        self.tick += 1
        if self.tick % Config.TICKS_PER_DAY == 0:
            self.day += 1
        if self.day >= Config.DAYS_PER_SEASON:
            self.day = 0
            self.season_index += 1
            if self.season_index % 4 == 0:
                self.year += 1

        # Clima natural
        if random.random() < 0.05:
            weathers = ["despejado", "nublado", "lluvia", "tormenta", "niebla", "viento fuerte"]
            self.weather = random.choice(weathers)
            self.temperature += random.uniform(-3, 3)
            self.temperature = max(-10, min(45, self.temperature))

        # Eventos naturales espontáneos (raros)
        if random.random() < 0.002:
            natural_events = [
                ("Terremoto leve", "geological", 0.3),
                ("Inundación local", "weather", 0.4),
                ("Plaga de langostas", "disease", 0.5),
                ("Aurora boreal", "weather", 0.0),  # Solo cosmético
                ("Eclipse solar", "weather", 0.1),
            ]
            picked = random.choice(Config.NATURAL_EVENTS or natural_events)
            if isinstance(picked, dict):
                name = picked.get("name", "Evento natural")
                etype = picked.get("event_type", picked.get("type", "natural"))
                severity = picked.get("severity", 0.2)
            else:
                name, etype, severity = picked
            event = WorldEvent(
                id=str(uuid.uuid4()),
                name=name, event_type=etype,
                description=f"Evento natural: {name}",
                severity=severity,
                location={"x": random.uniform(0, Config.WORLD_SIZE),
                          "y": random.uniform(0, Config.WORLD_SIZE),
                          "radius": random.uniform(50, 200)},
                duration_remaining=random.randint(5, 30),
                source="natural",
            )
            self.active_events.append(event)
            self.history.append({"tick": self.tick, "event": name, "type": "natural"})

        # Decrementar duración de eventos activos
        for event in self.active_events:
            event.duration_remaining -= 1
        self.active_events = [e for e in self.active_events if e.duration_remaining > 0]

        # Regeneración natural de recursos
        for key in self.resources:
            regen = random.uniform(0, 0.5)
            self.resources[key] = min(100, self.resources[key] + regen)


# ══════════════════════════════════════════════════════════════════════════
# REGISTRO DE CLIENTES (CIVILIZACIONES)
# ══════════════════════════════════════════════════════════════════════════

@dataclass
class ConnectedClient:
    client_id: str
    name: str
    websocket: WebSocket
    color: str
    spawn_x: float
    spawn_y: float
    is_viewer: bool = False
    population_count: int = 0
    connected_at: float = field(default_factory=time.time)


# ══════════════════════════════════════════════════════════════════════════
# SERVIDOR PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════

class GenesisServer:
    def __init__(self):
        self.policy = load_policy(Config.POLICY_PATH)
        self.world = WorldState()
        self.clients: Dict[str, ConnectedClient] = {}
        self.individuals: Dict[str, dict] = {}  # Todos los individuos por ID
        self.terrain_items: list = []  # Items en el terreno puestos por el Dios
        self.god: Optional[GodMind] = None
        self.observer: Optional[ObserverMind] = None
        self.running = False
        self.db: Optional[aiosqlite.Connection] = None
        self.pending_cross_civ: Dict[str, dict] = {}
        self.pending_server_conversations: Dict[str, dict] = {}
        self.interaction_history_buffer: List[dict] = []
        self.story_summaries: List[dict] = []
        self.recent_deaths: List[dict] = []
        self.recent_births: List[dict] = []
        self._history_summary_running = False
        self._last_state_broadcast = 0.0
        self._last_motion_broadcast = 0.0
        self._observer_report_running = False
        self.world_expansion_players = 0
        self.client_name_by_id: Dict[str, str] = {}

    def _player_clients(self) -> Dict[str, ConnectedClient]:
        return {
            cid: client
            for cid, client in self.clients.items()
            if not getattr(client, "is_viewer", False)
        }

    @staticmethod
    def _client_name_key(name: str) -> str:
        return str(name or "").strip().casefold()

    def _owner_name_for_individual(self, ind: dict) -> str:
        identity = ind.get("identity", {}) if isinstance(ind.get("identity", {}), dict) else {}
        meta = ind.get("meta", {}) if isinstance(ind.get("meta", {}), dict) else {}
        return (
            identity.get("client_name")
            or identity.get("civilization_name")
            or meta.get("client_name")
            or self.client_name_by_id.get(identity.get("client_id", ""), "")
        )

    def _stamp_individual_owner(self, ind: dict, client_id: str, client_name: str):
        identity = ind.setdefault("identity", {})
        identity["client_id"] = client_id
        identity["client_name"] = client_name
        identity["civilization_name"] = client_name
        ind.setdefault("meta", {})["client_name"] = client_name
        return ind

    def _is_individual_owner_connected(self, ind: dict) -> bool:
        identity = ind.get("identity", {}) if isinstance(ind.get("identity", {}), dict) else {}
        return identity.get("client_id") in self._player_clients()

    def _inactive_individuals_for_client_name(self, client_name: str) -> list:
        key = self._client_name_key(client_name)
        if not key:
            return []
        active_players = self._player_clients()
        matches = []
        for ind in self.individuals.values():
            if not ind.get("meta", {}).get("alive", True):
                continue
            identity = ind.get("identity", {}) if isinstance(ind.get("identity", {}), dict) else {}
            old_client_id = identity.get("client_id", "")
            if old_client_id and old_client_id in active_players:
                continue
            if self._client_name_key(self._owner_name_for_individual(ind)) == key:
                matches.append(ind)
        return matches

    async def _reactivate_individuals_for_client(self, client_id: str, client_name: str) -> list:
        """Reasigna individuos de una civilizacion reconectada al nuevo websocket."""
        key = self._client_name_key(client_name)
        if not key:
            return []
        active_players = self._player_clients()
        restored = []
        changed = []
        for ind in self.individuals.values():
            if not ind.get("meta", {}).get("alive", True):
                continue
            identity = ind.get("identity", {}) if isinstance(ind.get("identity", {}), dict) else {}
            old_client_id = identity.get("client_id", "")
            owner_name = self._owner_name_for_individual(ind)
            if self._client_name_key(owner_name) != key:
                continue
            if old_client_id and old_client_id in active_players and old_client_id != client_id:
                continue
            if old_client_id != client_id:
                self._stamp_individual_owner(ind, client_id, client_name)
                changed.append(ind)
            else:
                self._stamp_individual_owner(ind, client_id, client_name)
            restored.append(self._strip_client_prompt_state(json.loads(json.dumps(ind, ensure_ascii=False))))
        if self.db:
            for ind in changed:
                await self.save_individual(ind)
        return restored

    def _map_row_height(self) -> float:
        return Config.WORLD_SIZE / 3.0

    def _world_expansion_count(self) -> int:
        active_players = len(self._player_clients())
        if active_players > self.world_expansion_players:
            self.world_expansion_players = active_players
        return self.world_expansion_players

    def _world_side(self) -> float:
        return Config.WORLD_SIZE + self._world_expansion_count() * self._map_row_height()

    def _world_width(self) -> float:
        return self._world_side()

    def _world_height(self) -> float:
        return self._world_side()

    def _world_dimensions(self) -> dict:
        return {
            "width": self._world_width(),
            "height": self._world_height(),
            "base_width": Config.WORLD_SIZE,
            "base_height": Config.WORLD_SIZE,
            "row_height": self._map_row_height(),
            "extra_rows": self._world_expansion_count(),
            "active_players": len(self._player_clients()),
            "shape": "square",
        }

    async def initialize(self):
        """Inicializa el servidor, la DB, el Dios y el Observador."""
        Config.HISTORY_SUMMARY_INTERVAL = policy_int(
            self.policy, "runtime.history_summary_interval", Config.HISTORY_SUMMARY_INTERVAL
        )
        Config.OBSERVER_INTERVAL = policy_int(
            self.policy, "runtime.observer_interval_ticks", Config.OBSERVER_INTERVAL
        )
        Config.NATURAL_EVENTS = policy_list(self.policy, "natural_events", [])

        # Directorio de reportes
        import os
        os.makedirs(Config.REPORTS_DIR, exist_ok=True)

        # Base de datos
        self.db = await aiosqlite.connect(Config.DB_PATH)
        await self._init_db()
        await self._load_story_summaries()

        if not Config.ENABLE_LLM:
            logger.info("Dios y Observador desactivados por configuracion.")
            logger.info("Mundo GENESIS inicializado")
            return

        # Motor LLM del Dios y Observador
        try:
            import aiohttp
            async with aiohttp.ClientSession() as session:
                if Config.ENGINE == "ollama":
                    async with session.get(f"{Config.OLLAMA_URL}/api/tags") as resp:
                        tags = await resp.json()
                        models = [m["name"] for m in tags.get("models", [])]
                        logger.info(f"Modelos disponibles en Ollama: {models}")
                else:
                    async with session.get(f"{Config.OLLAMA_URL}/v1/models") as resp:
                        data = await resp.json()
                        models = [m["id"] for m in data.get("data", [])]
                        logger.info(f"Modelos disponibles en LM Studio: {models}")

            self.god = GodMind(None, Config.GOD_MODEL, Config.ENGINE, policy=self.policy)
            self.god.ollama_url = Config.OLLAMA_URL
            logger.info(f"Dios inicializado - {Config.ENGINE}:{Config.GOD_MODEL or '(modelo cargado)'}")

            self.observer = ObserverMind(Config.OLLAMA_URL, Config.OBSERVER_MODEL, Config.ENGINE, policy=self.policy)
            logger.info(f"Observador inicializado - {Config.ENGINE}:{Config.OBSERVER_MODEL or '(modelo cargado)'}")

        except Exception as e:
            logger.warning(f"No se pudo conectar con el motor LLM ({Config.ENGINE}): {e}")
            logger.warning("  Abre LM Studio con un modelo cargado o inicia Ollama.")
            self.god = None
            self.observer = None

        logger.info("Mundo GENESIS inicializado")

    async def _init_db(self):
        await self.db.execute("""
            CREATE TABLE IF NOT EXISTS individuals (
                id TEXT PRIMARY KEY,
                client_id TEXT,
                data JSON,
                alive BOOLEAN DEFAULT 1,
                created_tick INTEGER,
                updated_tick INTEGER
            )
        """)
        await self.db.execute("""
            CREATE TABLE IF NOT EXISTS world_history (
                tick INTEGER,
                event_type TEXT,
                data JSON,
                timestamp REAL
            )
        """)
        await self.db.execute("""
            CREATE TABLE IF NOT EXISTS god_decisions (
                cycle INTEGER,
                analysis TEXT,
                interventions JSON,
                narrative TEXT,
                timestamp REAL
            )
        """)
        await self.db.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tick INTEGER,
                participant_a TEXT,
                participant_b TEXT,
                participant_a_id TEXT,
                participant_b_id TEXT,
                turns JSON,
                dialogue JSON,
                outcome TEXT,
                knowledge_exchanged TEXT,
                new_knowledge TEXT,
                relationship TEXT,
                conflict BOOLEAN DEFAULT 0,
                romantic BOOLEAN DEFAULT 0,
                thoughts JSON,
                timestamp REAL
            )
        """)
        cursor = await self.db.execute("PRAGMA table_info(conversations)")
        columns = {row[1] for row in await cursor.fetchall()}
        if "participant_a_id" not in columns:
            await self.db.execute("ALTER TABLE conversations ADD COLUMN participant_a_id TEXT")
        if "participant_b_id" not in columns:
            await self.db.execute("ALTER TABLE conversations ADD COLUMN participant_b_id TEXT")
        if "turns" not in columns:
            await self.db.execute("ALTER TABLE conversations ADD COLUMN turns JSON")
        await self.db.execute("""
            CREATE TABLE IF NOT EXISTS story_summaries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tick INTEGER,
                title TEXT,
                summary TEXT,
                timeline JSON,
                themes JSON,
                participants JSON,
                raw JSON,
                timestamp REAL
            )
        """)
        await self.db.commit()

    async def _load_story_summaries(self):
        """Carga las ultimas cronicas para mantener continuidad historica."""
        try:
            cursor = await self.db.execute(
                "SELECT raw FROM story_summaries ORDER BY id DESC LIMIT 20"
            )
            rows = await cursor.fetchall()
            summaries = []
            for (raw,) in reversed(rows):
                try:
                    summaries.append(json.loads(raw))
                except Exception:
                    pass
            self.story_summaries = summaries
        except Exception:
            self.story_summaries = []

    async def save_individual(self, individual: dict):
        """Guarda o actualiza un individuo en la DB."""
        self._normalize_generation(individual)
        scrub_individual_generated_artifacts(individual)
        ind_id = individual.get("identity", {}).get("id", str(uuid.uuid4()))
        client_id = individual.get("identity", {}).get("client_id", "")
        await self.db.execute(
            "INSERT OR REPLACE INTO individuals (id, client_id, data, alive, created_tick, updated_tick) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (ind_id, client_id, json.dumps(individual, ensure_ascii=False),
             individual.get("meta", {}).get("alive", True),
             individual.get("meta", {}).get("created_at_tick", self.world.tick),
             self.world.tick)
        )
        await self.db.commit()

    def _strip_client_prompt_state(self, individual: dict) -> dict:
        """Clients may not persist per-individual system prompts on the server."""
        self_model = individual.get("self_model")
        if isinstance(self_model, dict):
            self_model.pop("custom_system_prompt", None)
            self_model.pop("custom_system_prompt_updated_at", None)
        return individual

    def _merge_knowledge_lists(self, existing: list, incoming: list) -> list:
        values = []
        for source in (incoming, existing):
            if not isinstance(source, list):
                continue
            for item in source:
                text = str(item).strip() if item is not None else ""
                if text and text.lower() != "null":
                    values.append(text[:160])
        return list(dict.fromkeys(values))[-250:]

    def _normalize_generation(self, individual: dict) -> int:
        meta = individual.setdefault("meta", {})
        try:
            generation = int(meta.get("generation", 1) or 1)
        except (TypeError, ValueError):
            generation = 1
        generation = max(1, generation)
        meta["generation"] = generation
        meta["generation_label"] = f"Generacion {generation}"
        return generation

    def _merge_server_relationships(self, existing: dict, incoming: dict) -> dict:
        """El servidor conserva adjudicaciones sociales sin borrar señales nuevas del cliente."""
        current = incoming if isinstance(incoming, dict) else {}
        saved = existing if isinstance(existing, dict) else {}
        merged = dict(current)

        current_aff = current.get("affinities", {}) if isinstance(current.get("affinities", {}), dict) else {}
        saved_aff = saved.get("affinities", {}) if isinstance(saved.get("affinities", {}), dict) else {}
        affinities = dict(current_aff)
        affinities.update(saved_aff)
        merged["affinities"] = affinities

        current_trust = current.get("trust", {}) if isinstance(current.get("trust", {}), dict) else {}
        saved_trust = saved.get("trust", {}) if isinstance(saved.get("trust", {}), dict) else {}
        trust = dict(current_trust)
        trust.update(saved_trust)
        if trust:
            merged["trust"] = trust

        for key in ("romantic_targets", "rivals", "children_ids", "rejected_by"):
            values = []
            for source in (current, saved):
                raw = source.get(key, []) if isinstance(source, dict) else []
                if isinstance(raw, list):
                    values.extend(x for x in raw if x)
            if values:
                merged[key] = list(dict.fromkeys(values))

        current_ec = current.get("encounter_count", {}) if isinstance(current.get("encounter_count", {}), dict) else {}
        saved_ec = saved.get("encounter_count", {}) if isinstance(saved.get("encounter_count", {}), dict) else {}
        encounter_count = dict(current_ec)
        for other_id, count in saved_ec.items():
            try:
                encounter_count[other_id] = max(int(encounter_count.get(other_id, 0)), int(count))
            except (TypeError, ValueError):
                encounter_count[other_id] = count
        if encounter_count:
            merged["encounter_count"] = encounter_count

        merged["partner_id"] = saved.get("partner_id") or current.get("partner_id")
        return merged

    def _merge_client_individual_update(self, existing: Optional[dict], incoming: dict) -> dict:
        """Fusiona estado mental del cliente sin permitir que pise movimiento servidor."""
        if not existing:
            return self._strip_client_prompt_state(incoming)

        merged = self._strip_client_prompt_state(incoming)
        server_loc = dict(existing.get("location", {}))
        client_loc = incoming.get("location", {}) if isinstance(incoming.get("location"), dict) else {}
        for key in ("current_activity", "activity_note", "movement_intent"):
            if key in client_loc:
                server_loc[key] = client_loc[key]
        merged["location"] = server_loc
        merged["relationships"] = self._merge_server_relationships(
            existing.get("relationships", {}),
            incoming.get("relationships", {}),
        )
        merged["knowledge"] = self._merge_knowledge_lists(
            existing.get("knowledge", []),
            incoming.get("knowledge", []),
        )
        generation = max(self._normalize_generation(existing), self._normalize_generation(merged))
        merged.setdefault("meta", {})["generation"] = generation
        merged["meta"]["generation_label"] = f"Generacion {generation}"

        # Mantener flags temporales del servidor si existieran.
        for key in ("_server_motion",):
            if key in existing:
                merged[key] = existing[key]

        return merged

    def _queue_interaction_for_history(self, data: dict, source: str = "conversation"):
        """Agrega una interaccion al buffer historico del Dios."""
        participants = data.get("participants", [])
        participant_ids = data.get("participant_ids", [])
        interaction = {
            "tick": data.get("tick", self.world.tick),
            "source": source,
            "participants": participants,
            "participant_ids": participant_ids,
            "dialogue": data.get("dialogue", [])[:8],
            "outcome": data.get("outcome", ""),
            "relationship": data.get("relationship", ""),
            "knowledge_exchanged": data.get("knowledge_exchanged"),
            "new_knowledge": data.get("new_knowledge"),
            "conflict": bool(data.get("conflict")),
            "romantic": bool(data.get("romantic")),
            "emotions": data.get("emotions", {}),
        }
        self.interaction_history_buffer.append(interaction)

        if (
            len(self.interaction_history_buffer) >= Config.HISTORY_SUMMARY_INTERVAL
            and not self._history_summary_running
        ):
            asyncio.create_task(self._summarize_interaction_history())
        self._maybe_schedule_observer_report()

    def _maybe_schedule_observer_report(self):
        """Genera un primer informe sociologico temprano cuando ya hay vida social observable."""
        if not self.observer or self._observer_report_running:
            return
        if getattr(self.observer, "period", 0) > 0:
            return
        if len(self.interaction_history_buffer) < max(6, min(12, Config.HISTORY_SUMMARY_INTERVAL)):
            return
        if not any(ind.get("meta", {}).get("alive", True) for ind in self.individuals.values()):
            return
        asyncio.create_task(self._consult_observer(reason="primer_material_social"))

    async def _record_individual_birth(self, ind: dict, source: str = "birth"):
        """Registra nacimientos/apariciones como materia prima para capitulos del Dios."""
        identity = ind.get("identity", {})
        bio = ind.get("biological", {})
        rels = ind.get("relationships", {})
        loc = ind.get("location", {})
        ind_id = identity.get("id")
        if not ind_id:
            return None
        generation = self._normalize_generation(ind)
        try:
            age = float(bio.get("age_years", 0) or 0)
        except (TypeError, ValueError):
            age = 0.0
        parents = rels.get("parents_ids", []) if isinstance(rels.get("parents_ids", []), list) else []
        birth = {
            "id": ind_id,
            "name": identity.get("name", "?"),
            "civ": identity.get("client_id", ""),
            "type": ind.get("type", "human"),
            "sex": bio.get("sex", "?"),
            "age": age,
            "generation": generation,
            "generation_label": f"Generacion {generation}",
            "parents_ids": parents,
            "tick": self.world.tick,
            "date": self.world.date_str,
            "location": {"x": loc.get("x", 500), "y": loc.get("y", 500)},
            "source": source,
        }
        self.recent_births.append(birth)
        self.recent_births = self.recent_births[-80:]

        is_newborn = age <= 1 or bool(parents)
        relation = "nacimiento" if is_newborn else "llegada"
        outcome = (
            f"Nacio {birth['name']} en la generacion {birth['generation']}."
            if is_newborn else
            f"{birth['name']} entro al mundo como fundador o nuevo habitante."
        )
        self._queue_interaction_for_history({
            "tick": self.world.tick,
            "participants": [birth["name"]],
            "dialogue": [outcome],
            "outcome": outcome,
            "relationship": relation,
            "romantic": False,
            "conflict": False,
            "emotions": {"world": "inicio"},
        }, "birth")
        await self._broadcast({"type": "birth_event", "birth": birth})
        return birth

    async def _record_individual_death(self, ind_id: str, cause: str = "desconocida", source: str = "unknown"):
        ind = self.individuals.get(ind_id)
        if not ind:
            return None

        meta = ind.setdefault("meta", {})
        if not meta.get("alive", True) and meta.get("death_tick") is not None:
            return None

        meta["alive"] = False
        meta["death_tick"] = self.world.tick
        meta["cause_of_death"] = cause

        bio = ind.get("biological", {})
        identity = ind.get("identity", {})
        loc = dict(ind.get("location", {}))
        try:
            age = float(bio.get("age_years", 0) or 0)
        except (TypeError, ValueError):
            age = 0.0
        death = {
            "id": ind_id,
            "name": identity.get("name", "?"),
            "civ": identity.get("client_id", ""),
            "type": ind.get("type", "human"),
            "sex": bio.get("sex", "?"),
            "age": age,
            "life_expectancy_years": bio.get("life_expectancy_years"),
            "cause": cause,
            "tick": self.world.tick,
            "date": self.world.date_str,
            "location": {"x": loc.get("x", 500), "y": loc.get("y", 500)},
            "source": source,
        }
        self.recent_deaths.append(death)
        self.recent_deaths = self.recent_deaths[-80:]

        await self.save_individual(ind)
        civ_id = identity.get("client_id", "")
        if civ_id in self.clients:
            self.clients[civ_id].population_count = max(0, self.clients[civ_id].population_count - 1)

        logger.info(f"Muere {death['name']} ({cause}, edad {age:.1f})")
        await self._broadcast({"type": "death_event", "death": death})
        self._queue_interaction_for_history({
            "tick": self.world.tick,
            "participants": [death["name"]],
            "dialogue": [f"{death['name']} murio: {cause}"],
            "outcome": f"Muerte permanente de {death['name']} a los {age:.1f} anos.",
            "relationship": "muerte",
            "emotions": {"world": "perdida"},
        }, "death")
        return death

    async def _summarize_interaction_history(self):
        """Cada N interacciones, pide al Dios una cronica del periodo."""
        self._history_summary_running = True
        try:
            while len(self.interaction_history_buffer) >= Config.HISTORY_SUMMARY_INTERVAL:
                batch = self.interaction_history_buffer[:Config.HISTORY_SUMMARY_INTERVAL]
                del self.interaction_history_buffer[:Config.HISTORY_SUMMARY_INTERVAL]
                previous = self.story_summaries[-1]["summary"] if self.story_summaries else ""

                if self.god and hasattr(self.god, "summarize_interactions"):
                    try:
                        summary = await self.god.summarize_interactions(batch, previous)
                    except Exception as e:
                        logger.error(f"Error resumiendo historia con Dios: {e}")
                        summary = self._fallback_story_summary(batch)
                else:
                    summary = self._fallback_story_summary(batch)

                normalized = self._normalize_story_summary(summary, batch)
                await self._save_story_summary(normalized)
                self.story_summaries.append(normalized)
                self.story_summaries = self.story_summaries[-100:]

                logger.info(f"Historia resumida por Dios: {normalized.get('title', 'Capitulo sin titulo')}")
                await self._broadcast({
                    "type": "story_summary",
                    "summary": normalized,
                })
        finally:
            self._history_summary_running = False
            if len(self.interaction_history_buffer) >= Config.HISTORY_SUMMARY_INTERVAL:
                asyncio.create_task(self._summarize_interaction_history())

    def _fallback_story_summary(self, batch: list) -> dict:
        participants = []
        conflicts = 0
        romances = 0
        births = 0
        deaths = 0
        knowledge = []
        for item in batch:
            participants.extend(item.get("participants", []))
            conflicts += 1 if item.get("conflict") else 0
            romances += 1 if item.get("romantic") else 0
            births += 1 if item.get("source") == "birth" else 0
            deaths += 1 if item.get("source") == "death" else 0
            if item.get("knowledge_exchanged"):
                knowledge.append(item["knowledge_exchanged"])
            if item.get("new_knowledge"):
                knowledge.append(item["new_knowledge"])
        unique = sorted(set(p for p in participants if p and p != "?"))
        return {
            "title": f"Cronica de {len(batch)} encuentros",
            "summary": (
                f"En este tramo ocurrieron {len(batch)} interacciones entre "
                f"{len(unique)} individuos. Hubo {conflicts} conflictos, "
                f"{romances} senales romanticas, {births} nacimientos o llegadas, "
                f"{deaths} muertes y {len(knowledge)} movimientos de conocimiento."
            ),
            "timeline": [
                f"{', '.join(i.get('participants', []) or ['?'])}: {i.get('outcome', 'sin desenlace')}"
                for i in batch[:8]
            ],
            "relationship_changes": [],
            "emergent_patterns": [],
            "knowledge_and_culture": knowledge[:8],
            "conflicts": [i.get("outcome", "") for i in batch if i.get("conflict")][:6],
            "romance_and_family": [i.get("outcome", "") for i in batch if i.get("romantic")][:6],
            "births_and_deaths": [i.get("outcome", "") for i in batch if i.get("source") in ("birth", "death")][:8],
            "next_watchlist": unique[:10],
            "divine_reflection": "El mundo produjo suficientes interacciones para formar un nuevo capitulo social.",
        }

    def _normalize_story_summary(self, summary: dict, batch: list) -> dict:
        if not isinstance(summary, dict):
            summary = {}
        participants = sorted(set(
            p for item in batch for p in item.get("participants", []) if p and p != "?"
        ))
        source_counts = {}
        for item in batch:
            src = item.get("source", "conversation")
            source_counts[src] = source_counts.get(src, 0) + 1
        normalized = {
            "tick": self.world.tick,
            "interaction_count": len(batch),
            "title": summary.get("title") or f"Capitulo en tick {self.world.tick}",
            "summary": summary.get("summary") or summary.get("divine_reflection") or "El Dios observa un nuevo tramo de historia.",
            "timeline": summary.get("timeline", []),
            "relationship_changes": summary.get("relationship_changes", []),
            "emergent_patterns": summary.get("emergent_patterns", []),
            "knowledge_and_culture": summary.get("knowledge_and_culture", []),
            "conflicts": summary.get("conflicts", []),
            "romance_and_family": summary.get("romance_and_family", []),
            "births_and_deaths": summary.get("births_and_deaths", []),
            "next_watchlist": summary.get("next_watchlist", []),
            "divine_reflection": summary.get("divine_reflection", ""),
            "participants": participants,
            "source_counts": source_counts,
            "timestamp": time.time(),
        }
        return normalized

    async def _save_story_summary(self, summary: dict):
        await self.db.execute(
            "INSERT INTO story_summaries (tick, title, summary, timeline, themes, participants, raw, timestamp) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                summary.get("tick", self.world.tick),
                summary.get("title", ""),
                summary.get("summary", ""),
                json.dumps(summary.get("timeline", []), ensure_ascii=False),
                json.dumps({
                    "relationship_changes": summary.get("relationship_changes", []),
                    "emergent_patterns": summary.get("emergent_patterns", []),
                    "knowledge_and_culture": summary.get("knowledge_and_culture", []),
                    "conflicts": summary.get("conflicts", []),
                    "romance_and_family": summary.get("romance_and_family", []),
                    "births_and_deaths": summary.get("births_and_deaths", []),
                    "next_watchlist": summary.get("next_watchlist", []),
                    "source_counts": summary.get("source_counts", {}),
                }, ensure_ascii=False),
                json.dumps(summary.get("participants", []), ensure_ascii=False),
                json.dumps(summary, ensure_ascii=False),
                summary.get("timestamp", time.time()),
            )
        )
        await self.db.commit()

    # ── Ciclo principal del mundo ──────────────────────────────────────

    async def run_world_loop(self):
        """Loop principal del mundo. Corre indefinidamente."""
        self.running = True
        logger.info("▶ Loop del mundo iniciado")

        while self.running:
            try:
                start = time.time()

                # 1. Avanzar tick
                self.world.advance_tick()

                # 2. Procesar interacciones entre individuos de distintos clientes
                await self._process_cross_client_interactions()

                # 2b. Procesar items en el terreno (bendiciones/maldiciones del Dios)
                await self._process_terrain_items()

                # 3. Consultar al Dios periódicamente
                if self.god and self.world.tick % Config.GOD_INTERVAL == 0:
                    await self._consult_god()

                # 3b. Consultar al Observador (nunca al mismo tick que el Dios)
                if self.observer and self.world.tick % Config.OBSERVER_INTERVAL == 0:
                    await self._consult_observer()

                # 4. El estado visual se emite desde el loop de movimiento.

                # 5. Log periódico
                if self.world.tick % 50 == 0:
                    pop = sum(c.population_count for c in list(self.clients.values()))
                    logger.info(
                        f"📊 Tick {self.world.tick} | {self.world.date_str} | "
                        f"{len(self.clients)} clientes | {pop} individuos | "
                        f"{len(self.world.active_events)} eventos activos"
                    )

                # Esperar para mantener el ritmo
                elapsed = time.time() - start
                sleep_time = max(0, Config.TICK_INTERVAL - elapsed)
                await asyncio.sleep(sleep_time)

            except Exception as e:
                logger.error(f"Error en world loop tick {self.world.tick}: {e}")
                await asyncio.sleep(Config.TICK_INTERVAL)

    async def run_motion_loop(self):
        """Movimiento autoritativo del servidor, independiente del tick del mundo."""
        import math
        self.running = True
        last = time.time()
        logger.info("Loop de movimiento iniciado")

        while self.running:
            try:
                now = time.time()
                dt = min(0.2, max(0.001, now - last))
                last = now
                self._advance_server_motion(dt)

                if now - self._last_motion_broadcast >= Config.MOTION_BROADCAST_INTERVAL:
                    self._last_motion_broadcast = now
                    await self._broadcast_motion_state()

                if now - self._last_state_broadcast >= Config.STATE_BROADCAST_INTERVAL:
                    self._last_state_broadcast = now
                    await self._broadcast_world_state()

                elapsed = time.time() - now
                await asyncio.sleep(max(0, Config.MOTION_INTERVAL - elapsed))
            except Exception as e:
                logger.error(f"Error en motion loop: {e}")
                await asyncio.sleep(Config.MOTION_INTERVAL)

    def _advance_server_motion(self, dt: float):
        """Integra posiciones de todos los individuos vivos en el servidor."""
        import math

        alive = [
            ind for ind in self.individuals.values()
            if ind.get("meta", {}).get("alive", True)
            and self._is_individual_owner_connected(ind)
        ]
        if not alive:
            return

        alive_by_id = {
            ind.get("identity", {}).get("id"): ind
            for ind in alive
            if ind.get("identity", {}).get("id")
        }

        civ_centers = {}
        for ind in alive:
            civ = ind.get("identity", {}).get("client_id", "")
            loc = ind.setdefault("location", {})
            loc.setdefault("x", self.clients.get(civ).spawn_x if civ in self.clients else self._world_width() / 2)
            loc.setdefault("y", self.clients.get(civ).spawn_y if civ in self.clients else self._world_height() / 2)
            bucket = civ_centers.setdefault(civ, {"x": 0.0, "y": 0.0, "n": 0})
            bucket["x"] += float(loc.get("x", self._world_width() / 2))
            bucket["y"] += float(loc.get("y", self._world_height() / 2))
            bucket["n"] += 1
        for bucket in civ_centers.values():
            bucket["x"] /= max(1, bucket["n"])
            bucket["y"] /= max(1, bucket["n"])

        for ind in alive:
            loc = ind.setdefault("location", {})
            bio = ind.setdefault("biological", {})
            psy = ind.setdefault("psychological", {})
            rels = ind.setdefault("relationships", {})
            civ = ind.get("identity", {}).get("client_id", "")
            client = self.clients.get(civ)
            spawn_x = client.spawn_x if client else self._world_width() / 2
            spawn_y = client.spawn_y if client else self._world_height() / 2
            center = civ_centers.get(civ, {"x": spawn_x, "y": spawn_y})

            x = float(loc.get("x", spawn_x))
            y = float(loc.get("y", spawn_y))
            tx = loc.get("target_x")
            ty = loc.get("target_y")
            dist_t = math.hypot((tx if tx is not None else x) - x, (ty if ty is not None else y) - y)
            next_retarget = float(loc.get("next_retarget_at", 0))
            intent = str(ind.get("self_model", {}).get("next_intent", loc.get("current_activity", "explora"))).lower()

            target_reached_distance = policy_num(self.policy, "motion.target_reached_distance", 18)
            if tx is None or ty is None or dist_t < target_reached_distance or time.time() >= next_retarget:
                openness = float(psy.get("openness", 0.5) or 0.5)
                ambition = float(psy.get("ambition", 0.5) or 0.5)
                curiosity = max(0.0, min(1.0, openness * 0.75 + ambition * 0.25))
                far_trip = random.random() < (0.22 + curiosity * 0.45)
                world_w = self._world_width()
                world_h = self._world_height()
                if "explor" in intent or "buscar" in intent or far_trip:
                    tx = random.uniform(25, world_w - 25)
                    ty = random.uniform(25, world_h - 25)
                else:
                    radius = random.uniform(90, 320)
                    angle = random.uniform(0, math.tau)
                    anchor_x = spawn_x * 0.45 + center["x"] * 0.55
                    anchor_y = spawn_y * 0.45 + center["y"] * 0.55
                    tx = max(20, min(world_w - 20, anchor_x + math.cos(angle) * radius))
                    ty = max(20, min(world_h - 20, anchor_y + math.sin(angle) * radius))
                loc["target_x"] = tx
                loc["target_y"] = ty
                retarget_min = policy_num(self.policy, "motion.retarget_min_seconds", 8)
                retarget_max = policy_num(self.policy, "motion.retarget_max_seconds", 28)
                if retarget_max < retarget_min:
                    retarget_max = retarget_min
                loc["next_retarget_at"] = time.time() + random.uniform(retarget_min, retarget_max)

            base_speed = loc.get("server_speed")
            if base_speed is None:
                base_speed = random.uniform(
                    policy_num(self.policy, "motion.base_speed_min", 22),
                    policy_num(self.policy, "motion.base_speed_max", 42),
                )
                if ind.get("type") == "robot":
                    base_speed += random.uniform(
                        policy_num(self.policy, "motion.robot_speed_bonus_min", 4),
                        policy_num(self.policy, "motion.robot_speed_bonus_max", 10),
                    )
                loc["server_speed"] = base_speed

            health = max(0.0, min(100.0, float(bio.get("current_health", 80) or 80)))
            health_factor = (
                policy_num(self.policy, "motion.health_factor_floor", 0.12)
                + policy_num(self.policy, "motion.health_factor_scale", 1.08) * (health / 100.0)
            )
            speed = float(base_speed) * health_factor
            if ind.get("type") != "robot":
                hunger = float(bio.get("hunger", 0) or 0)
                fatigue = float(bio.get("fatigue", 0) or 0)
                speed *= max(0.38, 1.0 - hunger * 0.4 - fatigue * 0.25)
            mood = str(psy.get("current_mood", "") or "").lower()
            if any(word in mood for word in ("duelo", "triste", "deprim", "miedo", "temor", "agot", "dolor")):
                speed *= 0.72
            elif any(word in mood for word in ("ansios", "confus", "estres")):
                speed *= 0.88
            elif any(word in mood for word in ("feliz", "eufor", "curios", "alegr", "entusiasm")):
                speed *= 1.06
            elif any(word in mood for word in ("ira", "furia", "enojo", "rabia")):
                speed *= 1.12
            if ind.get("_conversation_lock") or loc.get("current_activity") == "conversa":
                loc["x"] = x
                loc["y"] = y
                loc["current_activity"] = "conversa"
                loc["vx"] = vx = float(loc.get("vx", 0) or 0) * 0.15
                loc["vy"] = vy = float(loc.get("vy", 0) or 0) * 0.15
                continue

            damping = max(0.0, min(0.98, policy_num(self.policy, "motion.velocity_damping", 0.65)))
            vx = float(loc.get("vx", 0) or 0) * damping
            vy = float(loc.get("vy", 0) or 0) * damping
            dx_t = float(tx) - x
            dy_t = float(ty) - y
            dist_t = math.hypot(dx_t, dy_t)
            if dist_t > 0:
                arrival_distance = max(
                    target_reached_distance,
                    policy_num(self.policy, "motion.target_arrival_distance", 90),
                )
                arrival = max(0.18, min(1.0, dist_t / arrival_distance))
                target_acceleration = policy_num(self.policy, "motion.target_acceleration", 0.35)
                vx += dx_t / dist_t * speed * arrival * target_acceleration
                vy += dy_t / dist_t * speed * arrival * target_acceleration
            force_step = dt * policy_num(self.policy, "motion.social_force_scale", 2.4)

            dx_c = center["x"] - x
            dy_c = center["y"] - y
            dist_c = math.hypot(dx_c, dy_c)
            same_civ_max_distance = policy_num(self.policy, "motion.same_civ_max_distance", 360)
            if dist_c > same_civ_max_distance:
                pull = min(18, (dist_c - same_civ_max_distance) * 0.045)
                vx += dx_c / dist_c * pull * force_step
                vy += dy_c / dist_c * pull * force_step

            ind_id = ind.get("identity", {}).get("id")
            partner_id = rels.get("partner_id")
            romantic_ids = set(rels.get("romantic_targets", []) or [])
            rival_ids = set(rels.get("rivals", []) or [])
            affinities = rels.get("affinities", {})
            if not isinstance(affinities, dict):
                affinities = {}
            friend_ids = set()
            for other_id, affinity in affinities.items():
                try:
                    if float(affinity) >= policy_num(self.policy, "relationship_rules.friend_affinity_threshold", 0.52):
                        friend_ids.add(other_id)
                except (TypeError, ValueError):
                    continue
            for friend in ind.get("social", {}).get("friends", []) or []:
                friend_id = friend.get("id") if isinstance(friend, dict) else friend
                if friend_id:
                    friend_ids.add(friend_id)

            linked_ids = set(friend_ids) | romantic_ids | rival_ids
            if partner_id:
                linked_ids.add(partner_id)
            linked_ids.discard(ind_id)
            linked_ids.discard(None)

            for other_id in linked_ids:
                other = alive_by_id.get(other_id)
                if not other:
                    continue
                oloc = other.get("location", {})
                dx_l = float(oloc.get("x", x)) - x
                dy_l = float(oloc.get("y", y)) - y
                dl = math.hypot(dx_l, dy_l)
                if dl <= 0:
                    continue

                if other_id in rival_ids:
                    rival_distance = policy_num(self.policy, "motion.rival_repulsion_distance", 220)
                    if dl < rival_distance:
                        push = min(24, (rival_distance - dl) * 0.075)
                        vx -= dx_l / dl * push * force_step
                        vy -= dy_l / dl * push * force_step
                    continue

                pull = 0.0
                partner_distance = policy_num(self.policy, "motion.partner_distance", 26)
                romantic_distance = policy_num(self.policy, "motion.romantic_distance", 34)
                friend_distance = policy_num(self.policy, "motion.friend_distance", 48)
                if other_id == partner_id and dl > partner_distance:
                    pull = min(24, (dl - partner_distance) * 0.05)
                elif other_id in romantic_ids and dl > romantic_distance:
                    pull = min(16, (dl - romantic_distance) * 0.04)
                elif other_id in friend_ids and dl > friend_distance:
                    try:
                        affinity = float(affinities.get(other_id, 0.6))
                    except (TypeError, ValueError):
                        affinity = 0.6
                    pull = min(10, (dl - friend_distance) * 0.025 * max(0.5, affinity))

                if pull > 0:
                    vx += dx_l / dl * pull * force_step
                    vy += dy_l / dl * pull * force_step

            for other in alive:
                if other is ind:
                    continue
                oloc = other.get("location", {})
                dx_o = x - float(oloc.get("x", x))
                dy_o = y - float(oloc.get("y", y))
                do = math.hypot(dx_o, dy_o)
                separation_radius = policy_num(self.policy, "motion.separation_radius", 16)
                if 0 < do < separation_radius:
                    push = (
                        (separation_radius - do)
                        * policy_num(self.policy, "motion.separation_strength", 3.5)
                        * dt
                    )
                    vx += dx_o / do * push
                    vy += dy_o / do * push

            jitter = (
                policy_num(self.policy, "motion.jitter_min", 0.8)
                + float(psy.get("openness", 0.5) or 0.5)
                * policy_num(self.policy, "motion.jitter_openness_scale", 1.2)
            ) * dt
            vx += random.uniform(-jitter, jitter)
            vy += random.uniform(-jitter, jitter)

            max_velocity = (
                policy_num(self.policy, "motion.robot_max_velocity", 58)
                if ind.get("type") == "robot"
                else policy_num(self.policy, "motion.human_max_velocity", 50)
            )
            mag = math.hypot(vx, vy)
            if mag > max_velocity:
                vx *= max_velocity / mag
                vy *= max_velocity / mag

            next_x = x + vx * dt
            next_y = y + vy * dt
            if dist_t < target_reached_distance * 1.6 and (vx * dx_t + vy * dy_t) < 0:
                loc["next_retarget_at"] = 0
                vx *= 0.25
                vy *= 0.25
                next_x = x + vx * dt
                next_y = y + vy * dt

            x = next_x
            y = next_y

            if x < 5:
                x = 5
                vx = abs(vx) * 0.45
                loc["next_retarget_at"] = 0
            elif x > self._world_width() - 5:
                x = self._world_width() - 5
                vx = -abs(vx) * 0.45
                loc["next_retarget_at"] = 0
            if y < 5:
                y = 5
                vy = abs(vy) * 0.45
                loc["next_retarget_at"] = 0
            elif y > self._world_height() - 5:
                y = self._world_height() - 5
                vy = -abs(vy) * 0.45
                loc["next_retarget_at"] = 0

            loc["x"] = x
            loc["y"] = y
            loc["vx"] = vx
            loc["vy"] = vy
            loc.setdefault("current_activity", "explora")

    async def _process_terrain_items(self):
        """Procesa items del Dios en el terreno. Si un individuo pasa cerca, lo recoge."""
        import math
        to_remove = []
        for i, item in enumerate(self.terrain_items):
            ix, iy = item.get("x", 500), item.get("y", 500)
            radius = item.get("radius", 30)
            for ind_id, ind in list(self.individuals.items()):
                if not ind.get("meta", {}).get("alive", True):
                    continue
                if not self._is_individual_owner_connected(ind):
                    continue
                loc = ind.get("location", {})
                dist = math.hypot(loc.get("x", 0) - ix, loc.get("y", 0) - iy)
                if dist < radius:
                    # Individuo recoge el item
                    name = ind.get("identity", {}).get("name", "?")
                    effect = item.get("effect", "none")
                    value = item.get("value", 0)

                    if effect == "news":
                        read_by = item.setdefault("read_by", [])
                        if ind_id in read_by:
                            continue
                        news_text = str(item.get("news_text") or item.get("description") or "").strip()
                        if not news_text:
                            continue
                        read_by.append(ind_id)
                        mem = ind.setdefault("memory", {"short_term": [], "long_term": [], "opinions": {}, "knowledge": []})
                        mem.setdefault("short_term", []).append(f"Lei una noticia en el terreno: {news_text}")
                        news_bucket = mem.setdefault("news", [])
                        news_entry = {
                            "text": news_text[:500],
                            "source": item.get("source", "dashboard"),
                            "tick": self.world.tick,
                            "location": {"x": ix, "y": iy},
                        }
                        if not any(isinstance(n, dict) and n.get("text") == news_entry["text"] for n in news_bucket):
                            news_bucket.append(news_entry)
                            mem["news"] = news_bucket[-50:]
                        mem["short_term"] = mem.get("short_term", [])[-25:]
                        if self.db:
                            await self.save_individual(ind)
                        await self._broadcast({
                            "type": "news_read",
                            "tick": self.world.tick,
                            "individual_id": ind_id,
                            "individual_name": name,
                            "news": news_entry,
                        })
                        continue

                    if effect == "heal":
                        ind.setdefault("biological", {})["current_health"] = min(100,
                            ind["biological"].get("current_health", 80) + value)
                        logger.info(f"  🎁 {name} encontró {item.get('name', '?')} (+{value} HP)")
                    elif effect == "damage":
                        ind.setdefault("biological", {})["current_health"] = max(0,
                            ind["biological"].get("current_health", 80) + value)
                        logger.info(f"  ☠️ {name} cayó en {item.get('name', '?')} ({value} HP)")
                    elif effect == "knowledge":
                        k = item.get("knowledge_name", "saber antiguo")
                        if k not in ind.get("knowledge", []):
                            ind.setdefault("knowledge", []).append(k)
                            ind.setdefault("memory", {}).setdefault("short_term", []).append(
                                f"Descubri el saber: {k}"
                            )
                            logger.info(f"  📜 {name} descubrió: {k}")
                    elif effect == "mood":
                        ind.setdefault("psychological", {})["current_mood"] = item.get("mood", "esperanzado")
                        ind.setdefault("psychological", {})["happiness"] = min(1,
                            ind["psychological"].get("happiness", 0.5) + 0.2)
                        logger.info(f"  ✨ {name} fue bendecido: {item.get('name', '?')}")
                    elif effect == "fertility":
                        ind.setdefault("biological", {})["fertility"] = min(1,
                            ind["biological"].get("fertility", 0.5) + 0.3)
                        logger.info(f"  🌸 {name} recibió don de fertilidad")

                    if (
                        ind.get("biological", {}).get("current_health", 1) <= 0
                        and ind.get("meta", {}).get("alive", True)
                    ):
                        await self._record_individual_death(
                            ind_id,
                            f"efecto de {item.get('name', '?')}",
                            source="terrain_item",
                        )

                    ind.setdefault("memory", {}).setdefault("short_term", []).append(
                        f"Encontré: {item.get('name', '?')}")

                    if self.db:
                        await self.save_individual(ind)

                    # Broadcast
                    await self._broadcast({"type": "god_event", "event": {
                        "name": f"{name} encontró: {item.get('name', '?')}",
                        "description": item.get("description", ""),
                        "severity": 0.1}})

                    to_remove.append(i)
                    break  # solo un individuo por item

            # Items expiran después de 100 ticks
            item["age"] = item.get("age", 0) + 1
            if item["age"] > item.get("ttl", 100):
                to_remove.append(i)

        for i in sorted(set(to_remove), reverse=True):
            if i < len(self.terrain_items):
                self.terrain_items.pop(i)

    async def _consult_god(self):
        """Prepara el informe del mundo y consulta al Dios."""
        if not self.god:
            return

        # Construir resumen de civilizaciones
        civ_summaries = []
        for cid, client in self._player_clients().items():
            civ_summaries.append(
                f"[{client.name}] — {client.population_count} habitantes, "
                f"zona ({client.spawn_x:.0f}, {client.spawn_y:.0f})"
            )

        # Recoger individuos notables
        all_individuals = [i for i in self.individuals.values() if i.get("meta", {}).get("alive", True)]
        notables = build_notable_individuals(all_individuals)
        metrics = self._social_metrics(all_individuals)
        since_tick = max(0, self.world.tick - Config.OBSERVER_INTERVAL)
        period_social_history = await self._observer_period_history(since_tick)

        # Calcular estadísticas
        healths = [i.get("biological", {}).get("current_health", 50) for i in all_individuals]
        happinesses = [i.get("psychological", {}).get("happiness", 0.5) for i in all_individuals]

        world_summary = {
            "date": self.world.date_str,
            "season": self.world.season,
            "weather": f"{self.world.weather}, {self.world.temperature:.1f}°C",
            "total_population": len(all_individuals),
            "civilizations_summary": "\n".join(civ_summaries) or "Sin civilizaciones conectadas.",
            "avg_health": sum(healths) / max(len(healths), 1),
            "avg_happiness": sum(happinesses) / max(len(happinesses), 1),
            "conflict_level": metrics["conflict_level"],
            "resources": json.dumps(self.world.resources),
            "active_diseases": "ninguna",  # TODO: sistema de enfermedades
            "birth_rate": f"{len(self.recent_births[-20:])} nacimientos recientes",
            "death_rate": f"{len(self.recent_deaths[-20:])} muertes recientes",
            "recent_events": "\n".join(
                f"- {e.name} (severidad {e.severity})" for e in self.world.active_events
            ) or "Sin eventos activos.",
            "tensions": metrics["tensions"],
            "notable_individuals": notables,
        }

        try:
            decision = await self.god.observe_and_decide(world_summary)
            logger.info(f"✝ Dios observó: {decision.get('analysis', '...')[:100]}")

            god_publication = {
                "id": f"god-cycle-{self.god.cycle}-{self.world.tick}",
                "name": f"Observacion divina ciclo {self.god.cycle}",
                "description": decision.get("narrative_note") or decision.get("analysis", ""),
                "analysis": decision.get("analysis", ""),
                "severity": 0.0,
                "cycle": self.god.cycle,
                "tick": self.world.tick,
                "timestamp": time.time(),
            }
            await self._broadcast({
                "type": "god_event",
                "event": god_publication,
            })

            # Aplicar intervenciones del Dios
            for intervention in decision.get("interventions", []):
                event = WorldEvent(
                    id=str(uuid.uuid4()),
                    name=intervention.get("name", "Intervención divina"),
                    event_type=intervention.get("type", "unknown"),
                    description=intervention.get("description", ""),
                    severity=intervention.get("severity", 0.5),
                    location=intervention.get("location", {"x": 500, "y": 500, "radius": 100}),
                    duration_remaining=intervention.get("duration_ticks", 20),
                    source="god",
                    data=intervention,
                )
                self.world.active_events.append(event)
                logger.info(f"   ⚡ Intervención: {event.name} (severidad {event.severity})")

                # Broadcast al mundo
                await self._broadcast({
                    "type": "god_event",
                    "event": {
                        "id": event.id,
                        "name": event.name,
                        "description": event.description,
                        "severity": event.severity,
                        "location": event.location,
                        "duration": event.duration_remaining,
                        "cycle": self.god.cycle,
                        "tick": self.world.tick,
                        "timestamp": time.time(),
                    }
                })

            # Aplicar destinos individuales
            for fate in decision.get("individual_fates", []):
                fname = fate.get("name", "")
                for ind_id, ind in list(self.individuals.items()):
                    if ind.get("identity", {}).get("name", "") == fname:
                        hp_change = fate.get("health_change", 0)
                        if isinstance(hp_change, (int, float)):
                            ind.setdefault("biological", {})["current_health"] = max(0, min(100,
                                ind.get("biological", {}).get("current_health", 80) + hp_change))
                            if (
                                ind.get("biological", {}).get("current_health", 1) <= 0
                                and ind.get("meta", {}).get("alive", True)
                            ):
                                await self._record_individual_death(
                                    ind_id,
                                    f"destino divino: {fate.get('fate', '?')}",
                                    source="god",
                                )
                        mood = fate.get("mood_change")
                        if mood:
                            ind.setdefault("psychological", {})["current_mood"] = mood
                        ind.setdefault("memory", {}).setdefault("short_term", []).append(
                            f"Destino: {fate.get('fate', '?')}")
                        logger.info(f"   🎭 {fname}: {fate.get('fate', '?')} ({fate.get('reason', '')})")
                        break

            # Titular de periódico
            headline = decision.get("newspaper_headline", "")
            if headline:
                logger.info(f"   📰 {headline}")
                await self._broadcast({
                    "type": "god_event",
                    "event": {
                        "id": f"god-headline-{self.god.cycle}-{self.world.tick}",
                        "name": f"📰 {headline}",
                        "description": decision.get("narrative_note", ""),
                        "severity": 0.1,
                        "cycle": self.god.cycle,
                        "tick": self.world.tick,
                        "timestamp": time.time(),
                    }
                })

            # Items en el terreno
            import random as rnd
            for gift in decision.get("terrain_gifts", []):
                item = {
                    "name": gift.get("name", "objeto misterioso"),
                    "description": gift.get("description", ""),
                    "x": gift.get("x", rnd.uniform(100, max(100, self._world_width() - 100))),
                    "y": gift.get("y", rnd.uniform(100, max(100, self._world_height() - 100))),
                    "radius": gift.get("radius", 30),
                    "effect": gift.get("effect", "heal"),
                    "value": gift.get("value", 10),
                    "knowledge_name": gift.get("knowledge_name", ""),
                    "mood": gift.get("mood", "esperanzado"),
                    "age": 0,
                }
                self.terrain_items.append(item)
                logger.info(f"   🎁 Dios colocó: {item['name']} en ({item['x']:.0f}, {item['y']:.0f})")

            # También colocar items aleatorios cada ciclo del Dios
            for _ in range(rnd.randint(1, 3)):
                gifts = [
                    {"name": "Fruta curativa", "effect": "heal", "value": 15},
                    {"name": "Manantial de agua pura", "effect": "heal", "value": 20},
                    {"name": "Hierba medicinal", "effect": "heal", "value": 10},
                    {"name": "Planta venenosa", "effect": "damage", "value": -10},
                    {"name": "Zona de esporas tóxicas", "effect": "damage", "value": -15},
                    {"name": "Inscripción antigua", "effect": "knowledge", "knowledge_name": rnd.choice(["Astronomía básica", "Herbalismo", "Metalurgia básica", "Navegación por estrellas", "Técnica de caza", "Curtido de pieles", "Fermentación", "Construcción modular"])},
                    {"name": "Rayo de luz divina", "effect": "mood", "mood": "inspirado"},
                    {"name": "Bendición de fertilidad", "effect": "fertility"},
                    {"name": "Nido de miel silvestre", "effect": "heal", "value": 12},
                ]
                policy_gifts = policy_list(self.policy, "god_items", [])
                if policy_gifts:
                    gifts = policy_gifts
                g = dict(rnd.choice(gifts))
                g["x"] = rnd.uniform(50, max(50, self._world_width() - 50))
                g["y"] = rnd.uniform(50, max(50, self._world_height() - 50))
                g["radius"] = rnd.uniform(15, 40)
                g["age"] = 0
                self.terrain_items.append(g)

            # Guardar decisión en DB
            await self.db.execute(
                "INSERT INTO god_decisions (cycle, analysis, interventions, narrative, timestamp) "
                "VALUES (?, ?, ?, ?, ?)",
                (self.god.cycle, decision.get("analysis", ""),
                 json.dumps(decision.get("interventions", [])),
                 decision.get("narrative_note", ""), time.time())
            )
            await self.db.commit()

        except Exception as e:
            logger.error(f"Error consultando al Dios: {e}")

    async def _process_cross_client_interactions(self):
        """Procesa interacciones entre individuos de distintos clientes."""
        # TODO: Implementar encuentros, comercio, conflictos entre civilizaciones
        pass

    def _social_metrics(self, all_individuals: list) -> dict:
        ids = {
            ind.get("identity", {}).get("id")
            for ind in all_individuals
            if ind.get("identity", {}).get("id")
        }
        partner_pairs = set()
        rival_pairs = set()
        friend_counts = []
        isolated = 0
        leaders = []

        for ind in all_individuals:
            ind_id = ind.get("identity", {}).get("id")
            if not ind_id:
                continue
            rels = ind.get("relationships", {}) if isinstance(ind.get("relationships"), dict) else {}
            social = ind.get("social", {}) if isinstance(ind.get("social"), dict) else {}
            partner = rels.get("partner_id")
            if partner in ids:
                partner_pairs.add(tuple(sorted((ind_id, partner))))

            rivals = [rid for rid in rels.get("rivals", []) or [] if rid in ids]
            for rid in rivals:
                rival_pairs.add(tuple(sorted((ind_id, rid))))

            affinities = rels.get("affinities", {}) if isinstance(rels.get("affinities"), dict) else {}
            friends = set()
            for oid, affinity in affinities.items():
                try:
                    if oid in ids and float(affinity) >= policy_num(self.policy, "relationship_rules.friend_affinity_threshold", 0.52):
                        friends.add(oid)
                except (TypeError, ValueError):
                    continue
            for friend in social.get("friends", []) or []:
                fid = friend.get("id") if isinstance(friend, dict) else friend
                if fid in ids:
                    friends.add(fid)
            friend_counts.append(len(friends))

            romantic = [rid for rid in rels.get("romantic_targets", []) or [] if rid in ids]
            if not partner and not rivals and not friends and not romantic:
                isolated += 1

            try:
                leadership = float(social.get("leadership", 0) or 0)
            except (TypeError, ValueError):
                leadership = 0
            if leadership >= 0.7:
                leaders.append(ind.get("identity", {}).get("name", "?"))

        conflict_pairs = len(rival_pairs)
        if conflict_pairs == 0:
            conflict_level = "ninguno"
        elif conflict_pairs <= max(1, len(all_individuals) // 10):
            conflict_level = "bajo"
        elif conflict_pairs <= max(2, len(all_individuals) // 4):
            conflict_level = "medio"
        else:
            conflict_level = "alto"

        return {
            "partnerships": len(partner_pairs),
            "active_conflicts": conflict_pairs,
            "avg_friends": sum(friend_counts) / max(1, len(friend_counts)),
            "isolated_count": isolated,
            "emerging_leaders": ", ".join(leaders[:8]) if leaders else "sin lideres claros",
            "conflict_level": conflict_level,
            "tensions": ", ".join(f"{a}<->{b}" for a, b in list(rival_pairs)[:8]) or "Sin tensiones destacables.",
        }

    async def _observer_period_history(self, since_tick: int, limit: int = 120) -> str:
        """Compacta lo ocurrido en el semestre para el Observador sociologico."""
        if not self.db:
            return "Base de datos no disponible."
        sections = []
        try:
            cursor = await self.db.execute(
                "SELECT tick, participant_a, participant_b, turns, dialogue, outcome, relationship, conflict, romantic "
                "FROM conversations WHERE tick >= ? ORDER BY id DESC LIMIT ?",
                (since_tick, limit),
            )
            rows = await cursor.fetchall()
            if rows:
                lines = []
                for tick, a, b, turns_json, dialogue, outcome, relationship, conflict, romantic in reversed(rows[-60:]):
                    try:
                        turns = json.loads(turns_json or "[]")
                    except Exception:
                        turns = []
                    if turns:
                        sample = " | ".join(
                            f"{turn.get('speaker_name', '?')}: {turn.get('speech') or turn.get('body_language') or '(silencio)'}"[:180]
                            for turn in turns[:6]
                            if isinstance(turn, dict)
                        )
                    else:
                        try:
                            dialogue_lines = json.loads(dialogue or "[]")
                        except Exception:
                            dialogue_lines = []
                        sample = " | ".join(str(t)[:160] for t in dialogue_lines[:4])
                    flags = []
                    if conflict:
                        flags.append("conflicto")
                    if romantic:
                        flags.append("romance")
                    if relationship:
                        flags.append(str(relationship))
                    lines.append(
                        f"Tick {tick}: {a} y {b}. {outcome or 'sin desenlace registrado'}"
                        f" ({', '.join(flags) or 'vinculo cotidiano'}). Dialogo: {sample}"
                    )
                sections.append("CONVERSACIONES:\n" + "\n".join(lines))

            cursor = await self.db.execute(
                "SELECT tick, title, summary, raw FROM story_summaries WHERE tick >= ? ORDER BY id DESC LIMIT 12",
                (since_tick,),
            )
            stories = await cursor.fetchall()
            if stories:
                lines = []
                for tick, title, summary, raw in reversed(stories):
                    lines.append(f"Tick {tick}: {title}. {summary}")
                sections.append("CAPITULOS DEL DIOS:\n" + "\n".join(lines))

            cursor = await self.db.execute(
                "SELECT tick, event_type, data FROM world_history WHERE tick >= ? ORDER BY tick DESC LIMIT 40",
                (since_tick,),
            )
            events = await cursor.fetchall()
            if events:
                lines = []
                for tick, event_type, data in reversed(events):
                    lines.append(f"Tick {tick}: {event_type} {str(data)[:220]}")
                sections.append("EVENTOS DEL MUNDO:\n" + "\n".join(lines))
        except Exception as e:
            sections.append(f"No se pudo leer todo el historial semestral: {e}")

        births = [
            b for b in self.recent_births
            if int(b.get("tick", 0) or 0) >= since_tick
        ]
        deaths = [
            d for d in self.recent_deaths
            if int(d.get("tick", 0) or 0) >= since_tick
        ]
        if births:
            sections.append(
                "NACIMIENTOS:\n" + "\n".join(
                    f"Tick {b.get('tick')}: {b.get('name')} ({b.get('civ_name', b.get('civ', '?'))})"
                    for b in births[-40:]
                )
            )
        if deaths:
            sections.append(
                "MUERTES:\n" + "\n".join(
                    f"Tick {d.get('tick')}: {d.get('name')} murio por {d.get('cause', '?')}"
                    for d in deaths[-40:]
                )
            )

        return "\n\n".join(sections)[:16000] or "No hubo eventos sociales registrados en este semestre."

    async def _consult_observer(self, reason: str = "periodic"):
        """El Observador analiza la situación y genera informe."""
        if not self.observer:
            return
        if self._observer_report_running:
            return
        self._observer_report_running = True

        try:
            all_individuals = [i for i in self.individuals.values() if i.get("meta", {}).get("alive", True)]
            if not all_individuals:
                return
            metrics = self._social_metrics(all_individuals)
            since_tick = max(0, self.world.tick - Config.OBSERVER_INTERVAL)
            period_social_history = await self._observer_period_history(since_tick)

            # Calcular estadísticas
            healths = [i.get("biological", {}).get("current_health", 50) for i in all_individuals]
            happinesses = [i.get("psychological", {}).get("happiness", 0.5) for i in all_individuals]
            stresses = [i.get("psychological", {}).get("stress_level", 0.5) for i in all_individuals]
            ages = [i.get("biological", {}).get("age_years", 25) for i in all_individuals]
            incomes = [i.get("economic", {}).get("income_monthly", 0) for i in all_individuals]
            sexes = [i.get("biological", {}).get("sex", "?") for i in all_individuals]

            # Distribución por sexo
            sex_dist = {}
            for s in sexes:
                sex_dist[s] = sex_dist.get(s, 0) + 1

            # Profesiones
            profs = {}
            for i in all_individuals:
                p = i.get("economic", {}).get("profession", "sin profesión")
                profs[p] = profs.get(p, 0) + 1
            top_profs = sorted(profs.items(), key=lambda x: -x[1])[:5]

            # Gini simplificado
            sorted_inc = sorted(incomes)
            n = len(sorted_inc)
            if n > 0 and sum(sorted_inc) > 0:
                gini = sum((2 * (i + 1) - n - 1) * sorted_inc[i] for i in range(n)) / (n * sum(sorted_inc))
            else:
                gini = 0

            obs_data = {
                "period": self.observer.period + 1,
                "period_scope": (
                    f"Tick {since_tick} a {self.world.tick}. "
                    f"Aproximadamente 6 meses simulados ({Config.OBSERVER_INTERVAL} horas/ticks)."
                ),
                "target_words": policy_int(self.policy, "runtime.observer_report_words", 500),
                "total_pop": len(all_individuals),
                "sex_distribution": str(sex_dist),
                "avg_age": sum(ages) / max(len(ages), 1),
                "birth_rate": f"{len(self.recent_births[-20:])} nacimientos recientes",
                "death_rate": f"{len(self.recent_deaths[-20:])} muertes recientes",
                "death_causes": "datos insuficientes",
                "avg_health": sum(healths) / max(len(healths), 1),
                "diseases": "ninguna activa",
                "critical_count": sum(1 for h in healths if h < 20),
                "avg_happiness": sum(happinesses) / max(len(happinesses), 1),
                "avg_stress": sum(stresses) / max(len(stresses), 1),
                "dominant_mood": "neutral",
                "mental_health_cases": 0,
                "avg_income": sum(incomes) / max(len(incomes), 1),
                "gini": abs(gini),
                "top_professions": ", ".join(f"{p}({c})" for p, c in top_profs),
                "unemployment_rate": "?",
                "world_resources": json.dumps(self.world.resources),
                "partnerships": metrics["partnerships"],
                "active_conflicts": metrics["active_conflicts"],
                "avg_friends": metrics["avg_friends"],
                "isolated_count": metrics["isolated_count"],
                "emerging_leaders": metrics["emerging_leaders"],
                "inter_civ_dynamics": "\n".join(
                    f"- {c.name}: {c.population_count} individuos"
                    for c in self.clients.values()
                ) or "Sin interacciones entre civilizaciones.",
                "period_events": "\n".join(
                    f"- {e.name} (sev. {e.severity})" for e in self.world.active_events
                ) or "Sin eventos.",
                "period_social_history": period_social_history,
                "changes_from_last": "Primer análisis." if self.observer.period == 0 else "Comparando con período anterior...",
            }
            report = await self.observer.analyze_period(obs_data)
            report["period"] = self.observer.period
            report["tick"] = self.world.tick
            report["period_scope"] = obs_data["period_scope"]
            report["target_words"] = obs_data["target_words"]
            report["source_history_chars"] = len(period_social_history)
            report["reason"] = reason
            report_text = report.get("report_text") or report.get("executive_summary", "")
            logger.info(f"🔬 Observador: {report.get('executive_summary', '...')[:120]}")

            # Guardar informe
            import os
            report_path = os.path.join(Config.REPORTS_DIR, f"period_{self.observer.period:04d}.json")
            with open(report_path, "w", encoding="utf-8") as f:
                json.dump(report, f, ensure_ascii=False, indent=2)

            # Broadcast resumen
            await self._broadcast({
                "type": "observer_report",
                "period": self.observer.period,
                "tick": self.world.tick,
                "summary": report_text[:700],
                "report": report,
                "patterns": len(report.get("observed_patterns", report.get("patterns_detected", []))),
                "anomalies": len(report.get("anomalies", [])),
                "predictions": len(report.get("predictions", [])),
            })

        except Exception as e:
            logger.error(f"Error en Observador: {e}")
        finally:
            self._observer_report_running = False

    def _build_world_state(self) -> dict:
        """Envía estado del mundo a todos los clientes."""
        # Construir lista de individuos para el dashboard
        individuals_list = []
        for ind_id, ind in list(self.individuals.items()):
            if not ind.get("meta", {}).get("alive", True):
                continue
            if not self._is_individual_owner_connected(ind):
                continue
            loc = ind.get("location", {})
            bio = ind.get("biological", {})
            psy = ind.get("psychological", {})
            cul = ind.get("cultural", {})
            eco = ind.get("economic", {})
            rels = ind.get("relationships", {})
            mem = ind.get("memory", {})
            self_model = ind.get("self_model", {})
            social = ind.get("social", {})
            generation = self._normalize_generation(ind)
            age = bio.get("age_years", 25)
            life_expectancy = bio.get("life_expectancy_years")
            if life_expectancy is None:
                life_expectancy = bio.get("design_life_years", 160 if ind.get("type") == "robot" else 82)
            try:
                life_left = max(0, float(life_expectancy) - float(age or 0))
            except (TypeError, ValueError):
                life_left = 0
            partner_id = rels.get("partner_id")
            romantic_ids = set(rels.get("romantic_targets", []) or [])
            rival_ids = set(rels.get("rivals", []) or [])
            affinities = rels.get("affinities", {})
            if not isinstance(affinities, dict):
                affinities = {}
            friend_ids = []
            for other_id, affinity in affinities.items():
                try:
                    is_friend = float(affinity) >= policy_num(self.policy, "relationship_rules.friend_affinity_threshold", 0.52)
                except (TypeError, ValueError):
                    is_friend = False
                if is_friend and other_id not in rival_ids and other_id != partner_id and other_id not in romantic_ids:
                    friend_ids.append(other_id)
            for friend in social.get("friends", []) or []:
                friend_id = friend.get("id") if isinstance(friend, dict) else friend
                if friend_id and friend_id not in rival_ids and friend_id != partner_id and friend_id not in romantic_ids:
                    friend_ids.append(friend_id)
            friend_ids = [
                fid for fid in dict.fromkeys(friend_ids)
                if fid in self.individuals and self.individuals[fid].get("meta", {}).get("alive", True)
            ][:24]
            social_friend_count = len(social.get("friends", []) or [])
            individuals_list.append({
                "id": ind_id,
                "name": ind.get("identity", {}).get("name", "?"),
                "public_traits": ind.get("identity", {}).get("public_traits", []),
                "type": ind.get("type", "human"),
                "sex": bio.get("sex", "?"),
                "generation": generation,
                "generation_label": f"Generacion {generation}",
                "civ": ind.get("identity", {}).get("client_id", ""),
                "x": loc.get("x", 500),
                "y": loc.get("y", 500),
                "vx": loc.get("vx", 0),
                "vy": loc.get("vy", 0),
                "target_x": loc.get("target_x"),
                "target_y": loc.get("target_y"),
                "health": bio.get("current_health", 50),
                "energy": bio.get("energy", None),
                "age": age,
                "life_expectancy_years": life_expectancy,
                "life_left_years": life_left,
                "mood": psy.get("current_mood", "neutral"),
                "happiness": psy.get("happiness", 0.5),
                "language": cul.get("native_language", "?"),
                "profession": eco.get("profession", "?"),
                "knowledge_count": len(ind.get("knowledge", [])),
                "friends": friend_ids,
                "friend_ids": friend_ids,
                "friends_count": max(social_friend_count, len(friend_ids)),
                "activity": loc.get("current_activity", "idle"),
                "partner_id": partner_id,
                "romantic_targets": rels.get("romantic_targets", []),
                "rivals": rels.get("rivals", []),
                "children_count": len(rels.get("children_ids", [])),
                "attractiveness": psy.get("attractiveness", 0.5),
                "self_understanding": self_model.get("self_understanding", ""),
                "private_goal": self_model.get("private_goal", ""),
                "emotional_summary": self_model.get("emotional_summary", ""),
                "social_focus": self_model.get("social_focus", ""),
                "next_intent": self_model.get("next_intent", ""),
                "last_thought": (
                    (mem.get("introspections") or [{}])[-1].get("emotional_summary", "")
                    if isinstance(mem.get("introspections"), list) and mem.get("introspections")
                    else ""
                ),
                "introspections": (
                    mem.get("introspections", [])[-24:]
                    if isinstance(mem.get("introspections"), list)
                    else []
                ),
            })

        return {
            "type": "world_state",
            "tick": self.world.tick,
            "date": self.world.date_str,
            "season": self.world.season,
            "weather": self.world.weather,
            "temperature": self.world.temperature,
            "world_width": self._world_width(),
            "world_height": self._world_height(),
            "map": self._world_dimensions(),
            "resources": self.world.resources,
            "active_events": [
                {"name": e.name, "type": e.event_type, "severity": e.severity,
                 "location": e.location, "remaining": e.duration_remaining, "source": e.source}
                for e in self.world.active_events
            ],
            "populations": {
                cid: {"name": c.name, "count": c.population_count,
                      "spawn": {"x": c.spawn_x, "y": c.spawn_y}, "color": c.color}
                for cid, c in list(self._player_clients().items())
            },
            "individuals": individuals_list,
            "recent_deaths": self.recent_deaths[-20:],
            "recent_births": self.recent_births[-20:],
            "terrain_items": [
                {"name": t.get("name", "?"), "x": t.get("x", 500), "y": t.get("y", 500),
                 "radius": t.get("radius", 20), "effect": t.get("effect", "heal"),
                 "description": t.get("description", ""), "ttl": t.get("ttl", 100),
                 "age": t.get("age", 0), "source": t.get("source", "")}
                for t in self.terrain_items
            ],
        }
    def _build_motion_state(self) -> dict:
        """Construye estado liviano: solo posicion/movimiento."""
        individuals = []
        for ind_id, ind in list(self.individuals.items()):
            if not ind.get("meta", {}).get("alive", True):
                continue
            if not self._is_individual_owner_connected(ind):
                continue
            loc = ind.get("location", {})
            identity = ind.get("identity", {})
            individuals.append({
                "id": ind_id,
                "name": identity.get("name", "?"),
                "civ": identity.get("client_id", ""),
                "x": loc.get("x", 500),
                "y": loc.get("y", 500),
                "vx": loc.get("vx", 0),
                "vy": loc.get("vy", 0),
                "activity": loc.get("current_activity", "idle"),
            })
        return {
            "type": "motion_state",
            "tick": self.world.tick,
            "world_width": self._world_width(),
            "world_height": self._world_height(),
            "map": self._world_dimensions(),
            "individuals": individuals,
        }

    async def _broadcast_world_state(self):
        """Envia estado completo del mundo a todos los clientes."""
        await self._broadcast(self._build_world_state())

    async def _broadcast_motion_state(self):
        """Envia posiciones livianas a todos los clientes."""
        await self._broadcast(self._build_motion_state())

    async def _broadcast(self, message: dict):
        """Envía mensaje a todos los clientes conectados."""
        dead = []
        for cid, client in list(self.clients.items()):
            try:
                await client.websocket.send_json(message)
            except Exception:
                dead.append(cid)
        for cid in dead:
            if cid in self.clients:
                logger.info(f"🔌 Cliente desconectado: {self.clients[cid].name}")
                del self.clients[cid]

    # ── Manejo de conexiones WebSocket ─────────────────────────────────

    async def handle_client(self, websocket: WebSocket):
        """Maneja la conexión de un nuevo cliente."""
        await websocket.accept()
        client_id = ""

        try:
            # Esperar registro
            reg = await websocket.receive_json()
            if reg.get("type") != "register":
                await websocket.close()
                return

            client_id = str(uuid.uuid4())
            is_viewer = bool(reg.get("viewer"))
            client_name = reg.get("name", f"Civilizacion-{len(self.clients)+1}")
            colors = ["#ff6b6b", "#4ecdc4", "#45b7d1", "#96ceb4",
                       "#ffeaa7", "#dfe6e9", "#fd79a8", "#6c5ce7"]

            # Asignar zona de spawn separada sobre un tablero cuadrado expandible.
            reactivatable = [] if is_viewer else self._inactive_individuals_for_client_name(client_name)
            player_index = self.world_expansion_players
            if is_viewer:
                spawn_x = self._world_width() / 2
                spawn_y = self._world_height() / 2
            elif reactivatable:
                xs = [float(ind.get("location", {}).get("x", self._world_width() / 2) or self._world_width() / 2) for ind in reactivatable]
                ys = [float(ind.get("location", {}).get("y", self._world_height() / 2) or self._world_height() / 2) for ind in reactivatable]
                spawn_x = sum(xs) / max(1, len(xs))
                spawn_y = sum(ys) / max(1, len(ys))
            else:
                row_height = self._map_row_height()
                self.world_expansion_players += 1
                side_after_join = Config.WORLD_SIZE + self.world_expansion_players * row_height
                spawn_x = random.choice([side_after_join * 0.28, side_after_join * 0.72]) + random.uniform(-90, 90)
                spawn_y = Config.WORLD_SIZE + player_index * row_height + row_height * 0.5 + random.uniform(-70, 70)
                spawn_x = max(40, min(side_after_join - 40, spawn_x))
                spawn_y = max(40, min(side_after_join - 40, spawn_y))

            client = ConnectedClient(
                client_id=client_id,
                name=client_name,
                websocket=websocket,
                color=colors[len(self.clients) % len(colors)],
                spawn_x=spawn_x,
                spawn_y=spawn_y,
                is_viewer=is_viewer,
            )
            self.clients[client_id] = client
            self.client_name_by_id[client_id] = client.name
            restored_individuals = []
            if not is_viewer:
                restored_individuals = await self._reactivate_individuals_for_client(client_id, client.name)
                client.population_count = len(restored_individuals)

            # Enviar confirmación con datos del mundo
            await websocket.send_json({
                "type": "registered",
                "client_id": client_id,
                "spawn": {"x": spawn_x, "y": spawn_y},
                "color": client.color,
                "world_size": self._world_width(),
                "world_width": self._world_width(),
                "world_height": self._world_height(),
                "viewer": is_viewer,
                "current_tick": self.world.tick,
                "date": self.world.date_str,
                "policy": scrub_policy_for_client(self.policy),
                "existing_population": len(restored_individuals),
                "existing_individuals": restored_individuals,
            })
            await websocket.send_json(self._build_world_state())

            logger.info(f"🏛️ Nueva civilización: {client.name} (spawn: {spawn_x:.0f}, {spawn_y:.0f})")

            # Loop de mensajes del cliente
            while True:
                data = await websocket.receive_json()
                await self._handle_client_message(client_id, data)

        except WebSocketDisconnect:
            if client_id in self.clients:
                logger.info(f"🔌 Desconectado: {self.clients[client_id].name}")
                del self.clients[client_id]
                await self._broadcast_world_state()
        except Exception as e:
            logger.error(f"Error con cliente: {e}")

    async def _handle_client_message(self, client_id: str, data: dict):
        """Procesa mensajes entrantes de un cliente."""
        msg_type = data.get("type")

        if msg_type == "individual_update":
            # Cliente envía estado actualizado de un individuo
            ind_data = data.get("individual", {})
            if client_id in self.clients:
                self._stamp_individual_owner(ind_data, client_id, self.clients[client_id].name)
            ind_id = ind_data.get("identity", {}).get("id")
            if ind_id:
                merged = self._merge_client_individual_update(self.individuals.get(ind_id), ind_data)
                self.individuals[ind_id] = merged
                await self.save_individual(merged)

        elif msg_type == "individual_born":
            ind_data = data.get("individual", {})
            ind_data = self._strip_client_prompt_state(ind_data)
            if client_id in self.clients:
                self._stamp_individual_owner(ind_data, client_id, self.clients[client_id].name)
            ind_id = ind_data.get("identity", {}).get("id")
            if ind_id:
                loc = ind_data.setdefault("location", {})
                loc.setdefault("x", self.clients.get(client_id).spawn_x if client_id in self.clients else self._world_width() / 2)
                loc.setdefault("y", self.clients.get(client_id).spawn_y if client_id in self.clients else self._world_height() / 2)
                loc.setdefault("vx", 0)
                loc.setdefault("vy", 0)
                loc.setdefault("current_activity", "explora")
                self.individuals[ind_id] = ind_data
                await self.save_individual(ind_data)
                if client_id in self.clients:
                    self.clients[client_id].population_count += 1
                await self._record_individual_birth(ind_data, source=client_id)
                logger.info(f"👶 Nació: {ind_data.get('identity', {}).get('name', '?')} en {self.clients.get(client_id, {})}")

        elif msg_type == "individual_died":
            ind_id = data.get("individual_id")
            if ind_id and ind_id in self.individuals:
                await self._record_individual_death(
                    ind_id,
                    data.get("cause", "desconocida"),
                    source=client_id,
                )

        elif msg_type == "population_sync":
            # Sincronización masiva de población
            count = data.get("count", 0)
            if client_id in self.clients:
                self.clients[client_id].population_count = count

        elif msg_type == "chat":
            await self._broadcast({
                "type": "chat",
                "from_client": client_id,
                "individual_id": data.get("individual_id"),
                "text": data.get("text"),
                "location": data.get("location"),
            })

        elif msg_type == "conversation":
            # Conversación entre individuos — guardar en DB + broadcast
            raw_turns = data.get("turns", []) or []
            data["turns"] = [
                turn for turn in raw_turns
                if self._is_real_dialogue_turn(turn)
            ]
            if raw_turns and len(data.get("turns", [])) < 2:
                logger.warning("Conversacion descartada: menos de dos turnos reales.")
                return
            participants = data.get("participants", [])
            participant_ids = data.get("participant_ids", [])
            logger.info(f"💬 Conversación: {' y '.join(participants)}")

            # Guardar permanentemente en DB
            try:
                await self.db.execute(
                    "INSERT INTO conversations (tick, participant_a, participant_b, participant_a_id, participant_b_id, turns, dialogue, outcome, "
                    "knowledge_exchanged, new_knowledge, relationship, conflict, romantic, thoughts, timestamp) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (data.get("tick", self.world.tick),
                     participants[0] if len(participants) > 0 else "?",
                     participants[1] if len(participants) > 1 else "?",
                     participant_ids[0] if len(participant_ids) > 0 else "",
                     participant_ids[1] if len(participant_ids) > 1 else "",
                     json.dumps(data.get("turns", []), ensure_ascii=False),
                     json.dumps(data.get("dialogue", []), ensure_ascii=False),
                     data.get("outcome", ""),
                     data.get("knowledge_exchanged") or "",
                     data.get("new_knowledge") or "",
                     data.get("relationship", "neutral"),
                     1 if data.get("conflict") else 0,
                     1 if data.get("romantic") else 0,
                     json.dumps(data.get("thoughts", {}), ensure_ascii=False),
                     time.time())
                )
                await self.db.commit()
            except Exception as e:
                logger.error(f"Error guardando conversación: {e}")

            await self._apply_conversation_knowledge_to_server(data)
            await self._broadcast({
                "type": "conversation",
                "tick": data.get("tick", self.world.tick),
                "participants": participants,
                "participant_ids": participant_ids,
                "turns": data.get("turns", []),
                "dialogue": data.get("dialogue", []),
                "outcome": data.get("outcome", ""),
                "knowledge_exchanged": data.get("knowledge_exchanged"),
                "new_knowledge": data.get("new_knowledge"),
                "relationship": data.get("relationship", "neutral"),
                "emotions": data.get("emotions", {}),
                "conflict": data.get("conflict", False),
                "romantic": data.get("romantic", False),
                "thoughts": data.get("thoughts", {}),
            })
            self._queue_interaction_for_history(data, "conversation")
            asyncio.create_task(self._evaluate_interaction_connotation(data, source="conversation"))

        elif msg_type == "cross_civ_turn":
            await self._handle_cross_civ_turn(client_id, data)

        elif msg_type == "cross_civ_reply":
            await self._handle_cross_civ_reply(client_id, data)

        elif msg_type == "cross_civ_continue":
            await self._handle_cross_civ_continue(client_id, data)

        elif msg_type == "query_nearby":
            # Cliente pregunta qué individuos de otros clientes hay cerca
            loc = data.get("location", {})
            radius = data.get("radius", 50)
            nearby = self._find_nearby(client_id, loc.get("x", 0), loc.get("y", 0), radius)
            await self.clients[client_id].websocket.send_json({
                "type": "nearby_individuals",
                "individuals": nearby,
            })

        elif msg_type == "server_conversation_start":
            await self._handle_server_conversation_start(client_id, data)

        elif msg_type == "server_conversation_continue":
            await self._handle_server_conversation_continue(client_id, data)

    def _policy_prompt(self, name: str, fallback: str) -> str:
        value = policy_get(self.policy, f"prompts.{name}", "")
        prompt = value if isinstance(value, str) and value.strip() else fallback
        if name in {"individual_decision", "blind_turn"} and isinstance(value, str) and value.strip():
            context = policy_get(self.policy, "prompts.internal_model_context", "")
            if isinstance(context, str) and context.strip() and "CONTEXTO INTERNO PARA EL MODELO" not in prompt:
                prompt = context.strip() + "\n\n" + prompt
        return prompt

    def _server_world_context_text(self) -> str:
        return (
            f"Tick {self.world.tick}. Fecha: {self.world.date_str}. "
            f"Clima: {self.world.weather}. Temporada: {self.world.season}. "
            f"Eventos activos: {', '.join(e.name for e in self.world.active_events[:4]) or 'sin eventos visibles'}."
        )

    def _turn_history(self, turns: list) -> list:
        return [
            {
                "speaker_id": turn.get("speaker_id"),
                "speaker_name": turn.get("speaker_name", "?"),
                "speech": turn.get("speech", ""),
                "body_language": turn.get("body_language", ""),
            }
            for turn in turns[-8:]
        ]

    def _is_real_dialogue_turn(self, turn: dict) -> bool:
        return schema_is_real_dialogue_turn(turn)

    async def _generate_server_blind_turn(self, speaker: dict, listener: dict, history: list) -> dict:
        ctx = build_blind_turn_context(
            speaker,
            listener,
            history,
            self._server_world_context_text(),
            self.policy,
        )
        prompt = self._policy_prompt("blind_turn", BLIND_TURN_PROMPT).format(**ctx)
        try:
            llm = create_llm(Config.ENGINE, Config.GOD_MODEL, Config.OLLAMA_URL)
            turn = await llm.chat("", prompt, temperature=0.88, max_tokens=900, json_mode=True)
        except Exception as e:
            logger.warning(
                f"Fallo LLM del servidor en turno de {speaker.get('identity', {}).get('name', '?')}: {e}"
            )
            turn = {
                "speech": "",
                "inner_thought": "",
                "emotion": speaker.get("psychological", {}).get("current_mood", "neutral"),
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
            logger.warning("El LLM del servidor no devolvio un objeto JSON de turno.")
            turn = {"speech": "", "body_language": "", "wants_to_continue": False, "_llm_failed": True, "_skip_dialogue": True}
        turn["speaker_id"] = speaker.get("identity", {}).get("id")
        turn["speaker_name"] = speaker.get("identity", {}).get("name", "?")
        turn["listener_id"] = listener.get("identity", {}).get("id")
        turn["generated_by"] = "server_llm"
        return sanitize_blind_turn(turn, speaker)

    def _conversation_payload_from_turns(self, participant_ids: list, turns: list, relationship: str = "server-mediated") -> dict:
        import copy
        turns = [
            sanitize_blind_turn(turn)
            for turn in (turns or [])
            if self._is_real_dialogue_turn(turn)
        ]

        a = self.individuals.get(participant_ids[0], {}) if len(participant_ids) > 0 else {}
        b = self.individuals.get(participant_ids[1], {}) if len(participant_ids) > 1 else {}
        names_by_id = {
            turn.get("speaker_id"): turn.get("speaker_name", "?")
            for turn in turns
            if turn.get("speaker_id")
        }
        participants = [
            a.get("identity", {}).get("name") or names_by_id.get(participant_ids[0], "?") if len(participant_ids) > 0 else "?",
            b.get("identity", {}).get("name") or names_by_id.get(participant_ids[1], "?") if len(participant_ids) > 1 else "?",
        ]
        dialogue = []
        for turn in turns:
            name = turn.get("speaker_name", "?")
            speech = str(turn.get("speech") or "").strip()
            body = str(turn.get("body_language") or "").strip()
            if speech:
                dialogue.append(f"{name}: {speech}")
            elif body:
                dialogue.append(f"{name} guarda silencio; {body}.")
            else:
                dialogue.append(f"{name} guarda silencio.")

        result = {}
        if a and b:
            try:
                result = apply_blind_conversation_results(
                    copy.deepcopy(a),
                    copy.deepcopy(b),
                    copy.deepcopy(turns),
                    None,
                    self.policy,
                )
            except Exception as e:
                logger.debug(f"No se pudo sintetizar resultado de conversacion: {e}")
                result = {}
        conv = result.get("conv", {}) if isinstance(result, dict) else {}
        return {
            "type": "conversation",
            "tick": self.world.tick,
            "participants": participants,
            "participant_ids": participant_ids,
            "turns": turns,
            "dialogue": conv.get("dialogue") or dialogue,
            "outcome": conv.get("outcome") or f"{participants[0]} y {participants[1]} intercambiaron {len(turns)} turnos mediados por el servidor.",
            "knowledge_exchanged": conv.get("knowledge_exchanged"),
            "new_knowledge": conv.get("new_knowledge_created"),
            "relationship": conv.get("relationship_change", relationship),
            "emotions": {"a": conv.get("a_emotion", ""), "b": conv.get("b_emotion", "")},
            "conflict": bool(result.get("conflict", False)) if isinstance(result, dict) else False,
            "romantic": bool(result.get("romantic", False)) if isinstance(result, dict) else False,
            "thoughts": conv.get("internal_thoughts", {}),
        }

    async def _apply_conversation_knowledge_to_server(self, data: dict):
        participant_ids = data.get("participant_ids") or []
        turns = data.get("turns") or []
        if not participant_ids or not turns:
            return

        def clean(value):
            if value is None:
                return None
            text = str(value).strip()
            if not text or text.lower() == "null":
                return None
            return text[:160]

        changed = set()
        for ind_id in participant_ids:
            ind = self.individuals.get(ind_id)
            if not ind:
                continue
            mem = ind.setdefault("memory", {"short_term": [], "long_term": [], "opinions": {}, "knowledge": []})
            known = ind.setdefault("knowledge", [])
            for turn in turns:
                speaker_id = turn.get("speaker_id")
                speaker_name = turn.get("speaker_name", "alguien")
                if speaker_id == ind_id:
                    learned = clean(turn.get("knowledge_learned"))
                    memory_text = f"Aprendi durante una conversacion: {learned}" if learned else ""
                else:
                    learned = clean(turn.get("knowledge_shared"))
                    memory_text = f"{speaker_name} me enseno: {learned}" if learned else ""
                if learned and learned not in known:
                    known.append(learned)
                    mem.setdefault("short_term", []).append(memory_text[:260])
                    changed.add(ind_id)
            mem["short_term"] = mem.get("short_term", [])[-25:]

        if self.db:
            for ind_id in changed:
                await self.save_individual(self.individuals[ind_id])

    async def _persist_conversation_event(self, data: dict, source: str = "conversation"):
        raw_turns = data.get("turns", []) or []
        data["turns"] = [
            turn for turn in raw_turns
            if self._is_real_dialogue_turn(turn)
        ]
        if raw_turns and len(data.get("turns", [])) < 2:
            logger.warning(f"Conversacion {source} descartada: menos de dos turnos reales.")
            return
        participants = data.get("participants", [])
        participant_ids = data.get("participant_ids", [])
        try:
            await self.db.execute(
                "INSERT INTO conversations (tick, participant_a, participant_b, participant_a_id, participant_b_id, turns, dialogue, outcome, "
                "knowledge_exchanged, new_knowledge, relationship, conflict, romantic, thoughts, timestamp) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (data.get("tick", self.world.tick),
                 participants[0] if len(participants) > 0 else "?",
                 participants[1] if len(participants) > 1 else "?",
                 participant_ids[0] if len(participant_ids) > 0 else "",
                 participant_ids[1] if len(participant_ids) > 1 else "",
                 json.dumps(data.get("turns", []), ensure_ascii=False),
                 json.dumps(data.get("dialogue", []), ensure_ascii=False),
                 data.get("outcome", ""),
                 data.get("knowledge_exchanged") or "",
                 data.get("new_knowledge") or "",
                 data.get("relationship", "neutral"),
                 1 if data.get("conflict") else 0,
                 1 if data.get("romantic") else 0,
                 json.dumps(data.get("thoughts", {}), ensure_ascii=False),
                 time.time())
            )
            await self.db.commit()
        except Exception as e:
            logger.error(f"Error guardando conversacion mediada: {e}")
        await self._apply_conversation_knowledge_to_server(data)
        await self._broadcast(data)
        self._queue_interaction_for_history(data, source)
        asyncio.create_task(self._evaluate_interaction_connotation(data, source=source))

    def _conversation_transcript_for_llm(self, data: dict) -> str:
        turns = data.get("turns") or []
        if turns:
            return "\n".join(
                f"{turn.get('speaker_name', '?')}: {turn.get('speech') or turn.get('body_language') or '(silencio)'}"
                for turn in turns[:12]
            )
        return "\n".join(str(line) for line in data.get("dialogue", [])[:12])

    def _participant_state_for_evaluation(self, participant_ids: list) -> list:
        state = []
        for ind_id in participant_ids[:2]:
            ind = self.individuals.get(ind_id, {})
            rels = ind.get("relationships", {}) if isinstance(ind.get("relationships", {}), dict) else {}
            other_id = next((pid for pid in participant_ids if pid != ind_id), "")
            state.append({
                "id": ind_id,
                "name": ind.get("identity", {}).get("name", "?"),
                "type": ind.get("type", "human"),
                "mood": ind.get("psychological", {}).get("current_mood", "neutral"),
                "public_traits": ind.get("identity", {}).get("public_traits", []),
                "private_interests": ind.get("self_model", {}).get("interests", [])[-10:],
                "affinity_to_other": rels.get("affinities", {}).get(other_id, 0.25),
                "trust_to_other": rels.get("trust", {}).get(other_id, 0.25) if isinstance(rels.get("trust", {}), dict) else 0.25,
                "encounters": rels.get("encounter_count", {}).get(other_id, 0) if isinstance(rels.get("encounter_count", {}), dict) else 0,
                "is_rival": other_id in (rels.get("rivals", []) or []),
                "is_romantic_target": other_id in (rels.get("romantic_targets", []) or []),
                "is_partner": rels.get("partner_id") == other_id,
            })
        return state

    def _world_knowledge_index(self, limit: int = 80) -> list:
        values = []
        for ind in self.individuals.values():
            for item in ind.get("knowledge", []) or []:
                text = str(item).strip()
                if text and text.lower() != "null":
                    values.append(text[:160])
        return list(dict.fromkeys(values))[-limit:]

    @staticmethod
    def _clean_knowledge_name(value) -> Optional[str]:
        if value is None:
            return None
        text = str(value).strip()
        if not text or text.lower() == "null":
            return None
        return text[:160]

    async def _evaluate_interaction_connotation(self, data: dict, source: str = "conversation"):
        """Dios/evaluador social: asigna afinidad, distancia, rasgos e intereses por interaccion."""
        if not Config.ENABLE_LLM:
            return
        participant_ids = [pid for pid in (data.get("participant_ids") or []) if pid]
        if len(participant_ids) < 2:
            return
        if not all(pid in self.individuals for pid in participant_ids[:2]):
            return

        prompt_template = self._policy_prompt("interaction_evaluation", "")
        if not prompt_template:
            return
        payload = {
            "source": source,
            "tick": data.get("tick", self.world.tick),
            "participants": data.get("participants", []),
            "participant_ids": participant_ids[:2],
            "transcript": self._conversation_transcript_for_llm(data),
            "outcome": data.get("outcome", ""),
            "relationship": data.get("relationship", ""),
            "participant_state": self._participant_state_for_evaluation(participant_ids[:2]),
            "existing_knowledge": self._world_knowledge_index(),
        }
        try:
            llm = create_llm(Config.ENGINE, Config.GOD_MODEL, Config.OLLAMA_URL)
            evaluation = await llm.chat(
                "",
                prompt_template.format(interaction_json=json.dumps(payload, ensure_ascii=False, indent=2)),
                temperature=0.25,
                max_tokens=1400,
                json_mode=True,
            )
        except Exception as e:
            logger.debug(f"No se pudo evaluar connotacion social: {e}")
            return
        if not isinstance(evaluation, dict):
            return
        applied = self._apply_interaction_evaluation(participant_ids[:2], evaluation)
        knowledge_event = await self._evaluate_and_apply_new_knowledge(participant_ids[:2], data, payload, source)
        if not applied and not knowledge_event:
            return

        event = {
            "type": "interaction_evaluation",
            "tick": data.get("tick", self.world.tick),
            "source": source,
            "participants": data.get("participants", []),
            "participant_ids": participant_ids[:2],
            "summary": evaluation.get("summary", ""),
            "connotation": evaluation.get("connotation", "neutral"),
            "shared_topics": evaluation.get("shared_topics", []),
            "relationship_tags": evaluation.get("relationship_tags", []),
            "participants_evaluation": applied,
            "new_knowledge": knowledge_event,
        }
        await self._broadcast(event)
        try:
            await self.db.execute(
                "INSERT INTO world_history (tick, event_type, data, timestamp) VALUES (?, ?, ?, ?)",
                (data.get("tick", self.world.tick), "interaction_evaluation", json.dumps(event, ensure_ascii=False), time.time())
            )
            await self.db.commit()
        except Exception:
            pass

    async def _evaluate_and_apply_new_knowledge(self, participant_ids: list, data: dict, payload: dict, source: str):
        prompt_template = self._policy_prompt("knowledge_evaluation", "")
        if not prompt_template:
            return None
        try:
            llm = create_llm(Config.ENGINE, Config.GOD_MODEL, Config.OLLAMA_URL)
            evaluation = await llm.chat(
                "",
                prompt_template.format(interaction_json=json.dumps(payload, ensure_ascii=False, indent=2)),
                temperature=0.15,
                max_tokens=800,
                json_mode=True,
            )
        except Exception as e:
            logger.debug(f"No se pudo evaluar creacion de saber: {e}")
            return None
        return await self._apply_new_knowledge_from_god(participant_ids, data, evaluation, source)

    async def _persist_new_knowledge_on_conversation(self, data: dict, knowledge_name: str):
        participant_ids = data.get("participant_ids") or []
        if len(participant_ids) < 2 or not self.db:
            return
        tick = data.get("tick", self.world.tick)
        try:
            cursor = await self.db.execute(
                "SELECT id, new_knowledge FROM conversations WHERE tick = ? "
                "AND ((participant_a_id = ? AND participant_b_id = ?) OR (participant_a_id = ? AND participant_b_id = ?)) "
                "ORDER BY id DESC LIMIT 1",
                (tick, participant_ids[0], participant_ids[1], participant_ids[1], participant_ids[0]),
            )
            row = await cursor.fetchone()
            if not row:
                return
            conv_id, current = row
            parts = [
                str(item).strip()
                for item in str(current or "").split(";")
                if str(item).strip()
            ]
            if knowledge_name not in parts:
                parts.append(knowledge_name)
            await self.db.execute(
                "UPDATE conversations SET new_knowledge = ? WHERE id = ?",
                ("; ".join(parts), conv_id),
            )
            await self.db.commit()
        except Exception as e:
            logger.debug(f"No se pudo marcar saber nuevo en conversacion: {e}")

    async def _apply_new_knowledge_from_god(self, participant_ids: list, data: dict, evaluation: dict, source: str):
        if not isinstance(evaluation, dict) or not evaluation.get("create"):
            return None
        name = self._clean_knowledge_name(
            evaluation.get("name") or evaluation.get("knowledge") or evaluation.get("title")
        )
        if not name:
            return None
        try:
            confidence = float(evaluation.get("confidence", 0) or 0)
        except (TypeError, ValueError):
            confidence = 0.0
        if confidence < policy_num(self.policy, "knowledge_creation.min_confidence", 0.62):
            return None

        existing = {str(k).strip().lower() for k in self._world_knowledge_index(limit=500)}
        if name.lower() in existing:
            return None

        raw_holders = evaluation.get("holders", [])
        holders = []
        if isinstance(raw_holders, list):
            holders = [hid for hid in raw_holders if hid in participant_ids]
        if not holders:
            holders = participant_ids[:2]

        description = str(evaluation.get("description") or "").strip()[:420]
        evidence = str(evaluation.get("evidence") or "").strip()[:420]
        knowledge_event = {
            "id": f"knowledge-{self.world.tick}-{uuid.uuid4().hex[:8]}",
            "name": name,
            "description": description,
            "evidence": evidence,
            "confidence": confidence,
            "holders": holders,
            "participants": data.get("participants", []),
            "participant_ids": participant_ids[:2],
            "tick": data.get("tick", self.world.tick),
            "source": source,
        }

        for ind_id in holders:
            ind = self.individuals.get(ind_id)
            if not ind:
                continue
            known = ind.setdefault("knowledge", [])
            if name not in known:
                known.append(name)
            mem = ind.setdefault("memory", {"short_term": [], "long_term": [], "opinions": {}, "knowledge": []})
            mem.setdefault("short_term", []).append(f"De esta conversacion surgio un saber nuevo: {name}")
            mem["short_term"] = mem["short_term"][-25:]
            knowledge_memory = mem.setdefault("knowledge", [])
            detail = {"name": name, "description": description, "tick": data.get("tick", self.world.tick)}
            if not any(isinstance(x, dict) and x.get("name") == name for x in knowledge_memory):
                knowledge_memory.append(detail)
                mem["knowledge"] = knowledge_memory[-50:]
            if self.db:
                await self.save_individual(ind)

        current_new = self._clean_knowledge_name(data.get("new_knowledge"))
        data["new_knowledge"] = f"{current_new}; {name}" if current_new and current_new != name else name
        await self._persist_new_knowledge_on_conversation(data, name)
        self._queue_interaction_for_history({
            "tick": data.get("tick", self.world.tick),
            "participants": data.get("participants", []),
            "participant_ids": participant_ids[:2],
            "dialogue": data.get("dialogue", [])[:4],
            "outcome": f"Nuevo saber reconocido: {name}",
            "relationship": data.get("relationship", ""),
            "knowledge_exchanged": data.get("knowledge_exchanged"),
            "new_knowledge": name,
        }, source="knowledge_creation")

        god_event = {
            "id": knowledge_event["id"],
            "name": f"Nuevo saber: {name}",
            "description": description or evidence or "Una conversacion produjo un saber nuevo.",
            "severity": 0.12,
            "type": "knowledge_created",
            "tick": data.get("tick", self.world.tick),
            "participants": data.get("participants", []),
            "holders": holders,
            "knowledge": knowledge_event,
        }
        await self._broadcast({"type": "god_event", "event": god_event})
        try:
            await self.db.execute(
                "INSERT INTO world_history (tick, event_type, data, timestamp) VALUES (?, ?, ?, ?)",
                (data.get("tick", self.world.tick), "knowledge_created", json.dumps(knowledge_event, ensure_ascii=False), time.time())
            )
            await self.db.commit()
        except Exception:
            pass
        return knowledge_event

    def _apply_interaction_evaluation(self, participant_ids: list, evaluation: dict) -> list:
        participant_items = evaluation.get("participants", [])
        if not isinstance(participant_items, list):
            return []
        by_id = {item.get("id"): item for item in participant_items if isinstance(item, dict) and item.get("id")}
        shared_topics = [
            str(topic)[:80]
            for topic in (evaluation.get("shared_topics", []) or [])
            if topic and str(topic).strip()
        ][:8]
        applied = []
        for ind_id in participant_ids:
            ind = self.individuals.get(ind_id)
            other_id = next((pid for pid in participant_ids if pid != ind_id), "")
            item = by_id.get(ind_id, {})
            if not ind or not other_id:
                continue
            rels = ind.setdefault("relationships", {})
            affinities = rels.setdefault("affinities", {})
            trust = rels.setdefault("trust", {})
            try:
                affinity_delta = max(-0.18, min(0.18, float(item.get("affinity_delta", 0) or 0)))
            except (TypeError, ValueError):
                affinity_delta = 0.0
            try:
                trust_delta = max(-0.18, min(0.18, float(item.get("trust_delta", 0) or 0)))
            except (TypeError, ValueError):
                trust_delta = 0.0

            default_affinity = policy_num(self.policy, "relationship_rules.default_affinity", 0.25)
            affinities[other_id] = max(0.0, min(1.0, float(affinities.get(other_id, default_affinity) or default_affinity) + affinity_delta))
            trust[other_id] = max(0.0, min(1.0, float(trust.get(other_id, default_affinity) or default_affinity) + trust_delta))
            encounters = rels.setdefault("encounter_count", {})
            try:
                encounters[other_id] = int(encounters.get(other_id, 0)) + 1
            except (TypeError, ValueError):
                encounters[other_id] = 1

            if item.get("rival") or evaluation.get("connotation") in ("hostil", "distancia", "conflicto"):
                if affinities[other_id] <= policy_num(self.policy, "relationship_rules.conflict_low_affinity_threshold", 0.12) or item.get("rival"):
                    rivals = rels.setdefault("rivals", [])
                    if other_id not in rivals:
                        rivals.append(other_id)
            if item.get("romantic_interest") and affinities[other_id] >= policy_num(self.policy, "relationship_rules.romance_affinity_threshold", 0.45):
                targets = rels.setdefault("romantic_targets", [])
                if other_id not in targets:
                    targets.append(other_id)
            if (
                item.get("romantic_interest")
                and affinities[other_id] >= policy_num(self.policy, "relationship_rules.partner_affinity_threshold", 0.62)
                and not rels.get("partner_id")
            ):
                other_rels = self.individuals.get(other_id, {}).get("relationships", {})
                other_aff = other_rels.get("affinities", {}).get(ind_id, 0)
                if other_aff >= policy_num(self.policy, "relationship_rules.partner_affinity_threshold", 0.62):
                    rels["partner_id"] = other_id

            self_model = ind.setdefault("self_model", {})
            for key, target_key in (("traits_added", "interaction_traits"), ("interests_added", "interests")):
                values = [
                    str(value)[:80]
                    for value in (item.get(key, []) or [])
                    if value and str(value).strip()
                ]
                if key == "interests_added":
                    values.extend(shared_topics)
                if values:
                    bucket = self_model.setdefault(target_key, [])
                    for value in values[:6]:
                        if value not in bucket:
                            bucket.append(value)
                    self_model[target_key] = bucket[-30:]

            if item.get("mood"):
                ind.setdefault("psychological", {})["current_mood"] = str(item.get("mood"))[:80]
            memory_text = item.get("memory") or evaluation.get("summary")
            if memory_text:
                mem = ind.setdefault("memory", {}).setdefault("short_term", [])
                mem.append(str(memory_text)[:280])
                ind["memory"]["short_term"] = mem[-25:]
            applied_item = {
                "id": ind_id,
                "other_id": other_id,
                "affinity_delta": affinity_delta,
                "trust_delta": trust_delta,
                "affinity": affinities[other_id],
                "trust": trust[other_id],
                "traits_added": item.get("traits_added", [])[:6] if isinstance(item.get("traits_added", []), list) else [],
                "interests_added": (item.get("interests_added", []) or [])[:6] if isinstance(item.get("interests_added", []), list) else [],
                "mood": item.get("mood"),
                "rival": bool(item.get("rival")),
                "romantic_interest": bool(item.get("romantic_interest")),
                "memory": memory_text,
            }
            applied.append(applied_item)
            asyncio.create_task(self.save_individual(ind))
        return applied

    async def _handle_server_conversation_start(self, client_id: str, data: dict):
        request_id = data.get("request_id") or str(uuid.uuid4())
        speaker_id = data.get("speaker_id")
        target_id = data.get("target_id")
        speaker = self.individuals.get(speaker_id)
        target = self.individuals.get(target_id)
        client = self.clients.get(client_id)
        if not client:
            return
        if not speaker or not target:
            await client.websocket.send_json({"type": "server_conversation_reply", "request_id": request_id, "complete": True, "error": "participante no encontrado"})
            return
        if speaker.get("identity", {}).get("client_id") != client_id:
            await client.websocket.send_json({"type": "server_conversation_reply", "request_id": request_id, "complete": True, "error": "speaker no pertenece al cliente"})
            return
        if not self._is_near_in_space(speaker, target):
            await client.websocket.send_json({"type": "server_conversation_reply", "request_id": request_id, "complete": True, "error": "participantes fuera de rango"})
            return

        speaker_snapshot = data.get("speaker_snapshot") if isinstance(data.get("speaker_snapshot"), dict) else speaker
        target_snapshot = data.get("target_snapshot") if isinstance(data.get("target_snapshot"), dict) else target
        first_turn = data.get("turn") or data.get("first_turn") or {}
        first_turn["speaker_id"] = speaker_id
        first_turn["speaker_name"] = speaker_snapshot.get("identity", {}).get("name", speaker.get("identity", {}).get("name", "?"))
        first_turn["listener_id"] = target_id
        first_turn.setdefault("generated_by", "client_llm")
        first_turn = sanitize_blind_turn(first_turn, speaker_snapshot)
        if first_turn.get("_llm_failed") or first_turn.get("_skip_dialogue"):
            await client.websocket.send_json({"type": "server_conversation_reply", "request_id": request_id, "complete": True, "error": "turno inicial sin respuesta LLM real"})
            return
        max_rounds = max(1, min(3, int(data.get("max_rounds", 1) or 1)))
        pending = {
            "client_id": client_id,
            "participant_ids": [speaker_id, target_id],
            "turns": [first_turn],
            "max_rounds": max_rounds,
            "server_replies": 0,
            "client_speaker": speaker_snapshot,
            "server_speaker": target_snapshot,
            "created_at": time.time(),
        }
        self.pending_server_conversations[request_id] = pending
        await self._continue_server_conversation(request_id, pending, target_snapshot, speaker_snapshot)

    async def _handle_server_conversation_continue(self, client_id: str, data: dict):
        request_id = data.get("request_id")
        pending = self.pending_server_conversations.get(request_id)
        if not pending or pending.get("client_id") != client_id:
            return
        participant_ids = pending.get("participant_ids", [])
        client_speaker = self.individuals.get(participant_ids[0])
        server_speaker = self.individuals.get(participant_ids[1])
        client = self.clients.get(client_id)
        if not client:
            return
        if not client_speaker or not server_speaker:
            await client.websocket.send_json({"type": "server_conversation_reply", "request_id": request_id, "complete": True, "error": "participante no encontrado"})
            return
        client_snapshot = data.get("speaker_snapshot") if isinstance(data.get("speaker_snapshot"), dict) else client_speaker
        server_snapshot = data.get("target_snapshot") if isinstance(data.get("target_snapshot"), dict) else server_speaker
        pending["client_speaker"] = client_snapshot
        pending["server_speaker"] = server_snapshot
        turn = data.get("turn", {}) or {}
        turn["speaker_id"] = participant_ids[0]
        turn["speaker_name"] = client_snapshot.get("identity", {}).get("name", client_speaker.get("identity", {}).get("name", "?"))
        turn["listener_id"] = participant_ids[1]
        turn.setdefault("generated_by", "client_llm")
        turn = sanitize_blind_turn(turn, client_snapshot)
        if turn.get("_llm_failed") or turn.get("_skip_dialogue"):
            self.pending_server_conversations.pop(request_id, None)
            await client.websocket.send_json({"type": "server_conversation_reply", "request_id": request_id, "complete": True, "error": "turno local sin respuesta LLM real"})
            return
        pending.setdefault("turns", []).append(turn)
        await self._continue_server_conversation(request_id, pending, server_snapshot, client_snapshot)

    async def _continue_server_conversation(self, request_id: str, pending: dict, server_speaker: dict, listener: dict):
        history = self._turn_history(pending.get("turns", []))
        reply = await self._generate_server_blind_turn(server_speaker, listener, history)
        if reply.get("_llm_failed") or reply.get("_skip_dialogue"):
            self.pending_server_conversations.pop(request_id, None)
            client = self.clients.get(pending.get("client_id"))
            if client:
                await client.websocket.send_json({
                    "type": "server_conversation_reply",
                    "request_id": request_id,
                    "complete": True,
                    "error": "turno del servidor sin respuesta LLM real",
                })
            return
        pending.setdefault("turns", []).append(reply)
        pending["server_replies"] = pending.get("server_replies", 0) + 1
        complete = (
            pending["server_replies"] >= pending.get("max_rounds", 1)
            or not reply.get("wants_to_continue", True)
            or not pending["turns"][-2].get("wants_to_continue", True)
        )
        payload = {
            "type": "server_conversation_reply",
            "request_id": request_id,
            "reply": reply,
            "complete": complete,
            "turns": pending.get("turns", []) if complete else None,
        }
        client = self.clients.get(pending.get("client_id"))
        if complete:
            self.pending_server_conversations.pop(request_id, None)
            event = self._conversation_payload_from_turns(
                pending.get("participant_ids", []),
                pending.get("turns", []),
                "server-mediated",
            )
            await self._persist_conversation_event(event, "server-mediated")
        if client:
            await client.websocket.send_json(payload)

    async def _handle_cross_civ_turn(self, client_id: str, data: dict):
        """Reenvia un turno cross-civ al cliente que posee al receptor."""
        request_id = data.get("request_id") or str(uuid.uuid4())
        target_id = data.get("target_id")
        target = self.individuals.get(target_id)
        if not target or not target.get("meta", {}).get("alive", True):
            return
        speaker_public = data.get("speaker", {}) or {}
        speaker_id = speaker_public.get("id") or (data.get("turn", {}) or {}).get("speaker_id")
        speaker = self.individuals.get(speaker_id)
        if not speaker or speaker.get("identity", {}).get("client_id") != client_id:
            return
        if not self._is_near_in_space(speaker, target):
            return
        target_client_id = target.get("identity", {}).get("client_id")
        if not target_client_id or target_client_id == client_id:
            return
        target_client = self.clients.get(target_client_id)
        source_client = self.clients.get(client_id)
        if not target_client or not source_client:
            return
        turn = data.get("turn", {}) or {}
        turn = sanitize_blind_turn(turn, speaker)
        if turn.get("_llm_failed") or turn.get("_skip_dialogue"):
            return

        self.pending_cross_civ[request_id] = {
            "from_client": client_id,
            "to_client": target_client_id,
            "target_id": target_id,
            "speaker": speaker_public,
            "turns": [turn],
            "max_rounds": max(1, min(3, int(data.get("max_rounds", 1) or 1))),
            "remote_replies": 0,
            "tick": data.get("tick", self.world.tick),
            "created_at": time.time(),
        }

        await target_client.websocket.send_json({
            "type": "cross_civ_turn",
            "request_id": request_id,
            "from_client": client_id,
            "target_id": target_id,
            "speaker": speaker_public,
            "turn": turn,
            "turns": self.pending_cross_civ[request_id]["turns"],
            "max_rounds": self.pending_cross_civ[request_id]["max_rounds"],
            "location": data.get("location", {}),
            "tick": data.get("tick", self.world.tick),
        })

    async def _handle_cross_civ_continue(self, client_id: str, data: dict):
        """Reenvia un turno adicional cross-civ al cliente dueño del receptor."""
        request_id = data.get("request_id")
        pending = self.pending_cross_civ.get(request_id)
        if not pending or pending.get("from_client") != client_id:
            return
        target_id = pending.get("target_id")
        target = self.individuals.get(target_id)
        source_client = self.clients.get(client_id)
        target_client = self.clients.get(pending.get("to_client"))
        if not source_client or not target_client or not target:
            return
        turn = data.get("turn", {}) or {}
        turn = sanitize_blind_turn(turn, self.individuals.get((data.get("speaker") or {}).get("id"), {}))
        if turn.get("_llm_failed") or turn.get("_skip_dialogue"):
            self.pending_cross_civ.pop(request_id, None)
            return
        pending.setdefault("turns", []).append(turn)
        await target_client.websocket.send_json({
            "type": "cross_civ_turn",
            "request_id": request_id,
            "from_client": client_id,
            "target_id": target_id,
            "speaker": data.get("speaker") or pending.get("speaker", {}),
            "turn": turn,
            "turns": pending.get("turns", []),
            "max_rounds": pending.get("max_rounds", 1),
            "location": data.get("location", {}),
            "tick": data.get("tick", self.world.tick),
        })

    async def _handle_cross_civ_reply(self, client_id: str, data: dict):
        """Completa un intercambio cross-civ de dos LLMs distintos."""
        request_id = data.get("request_id")
        pending = self.pending_cross_civ.get(request_id)
        if not pending:
            return
        if pending.get("to_client") != client_id:
            return
        speaker = pending.get("speaker", {})
        target = data.get("target", {})
        reply = data.get("reply", {})
        reply = sanitize_blind_turn(reply, target)
        if reply.get("_llm_failed") or reply.get("_skip_dialogue"):
            self.pending_cross_civ.pop(request_id, None)
            return
        pending.setdefault("turns", []).append(reply)
        pending["remote_replies"] = pending.get("remote_replies", 0) + 1
        previous_turn = pending["turns"][-2] if len(pending["turns"]) >= 2 else {}
        complete = (
            pending["remote_replies"] >= pending.get("max_rounds", 1)
            or not reply.get("wants_to_continue", True)
            or not previous_turn.get("wants_to_continue", True)
        )

        from_client = self.clients.get(pending.get("from_client"))
        if from_client:
            await from_client.websocket.send_json({
                "type": "cross_civ_reply",
                "request_id": request_id,
                "target": target,
                "reply": reply,
                "turns": pending.get("turns", []),
                "complete": complete,
                "max_rounds": pending.get("max_rounds", 1),
            })

        if complete:
            self.pending_cross_civ.pop(request_id, None)
            participant_ids = [
                speaker.get("id") or (pending.get("turns", [{}])[0]).get("speaker_id") or "",
                target.get("id") or pending.get("target_id") or "",
            ]
            event_data = self._conversation_payload_from_turns(
                participant_ids,
                pending.get("turns", []),
                "cross-civ",
            )
            event_data["tick"] = pending.get("tick", self.world.tick)
            event_data["relationship"] = "cross-civ"
            await self._persist_conversation_event(event_data, "cross-civ")

    def _motion_snapshot(self, entity: dict) -> tuple:
        loc = entity.get("location") if isinstance(entity.get("location"), dict) else entity
        return (
            float(loc.get("x", entity.get("x", 0)) or 0),
            float(loc.get("y", entity.get("y", 0)) or 0),
            float(loc.get("vx", entity.get("vx", 0)) or 0),
            float(loc.get("vy", entity.get("vy", 0)) or 0),
        )

    def _is_near_in_space(self, a: dict, b: dict, radius: float = None) -> bool:
        if radius is None:
            radius = policy_num(self.policy, "runtime.interaction_radius", 18)
        """True solo si estan cerca en el espacio ahora mismo."""
        ax, ay, avx, avy = self._motion_snapshot(a)
        bx, by, bvx, bvy = self._motion_snapshot(b)
        return math.hypot(bx - ax, by - ay) <= radius

    def _find_nearby(self, exclude_client: str, x: float, y: float, radius: float) -> list:
        """Encuentra individuos de OTROS clientes cerca de una posición."""
        nearby = []
        for ind_id, ind in self.individuals.items():
            if ind.get("identity", {}).get("client_id") == exclude_client:
                continue
            if not ind.get("meta", {}).get("alive", True):
                continue
            loc = ind.get("location", {})
            dx = loc.get("x", 0) - x
            dy = loc.get("y", 0) - y
            if (dx * dx + dy * dy) <= radius * radius:
                nearby.append({
                    "id": ind_id,
                    "name": ind.get("identity", {}).get("name", "?"),
                    "summary": Individual(data=ind).summary(),
                    "location": loc,
                })
        return nearby[:20]  # Limitar


# ══════════════════════════════════════════════════════════════════════════
# APP FASTAPI
# ══════════════════════════════════════════════════════════════════════════

app = FastAPI(
    title="GENESIS - World Server",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
STATIC_DIR = Path(__file__).resolve().parent / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/assets", StaticFiles(directory=str(STATIC_DIR), check_dir=False), name="assets")

server = GenesisServer()


def _request_http_url(request: Request) -> str:
    host = request.headers.get("host", f"localhost:{Config.PORT}")
    scheme = request.headers.get("x-forwarded-proto", request.url.scheme or "http")
    return f"{scheme}://{host}"


def _request_ws_url(request: Request) -> str:
    http_url = _request_http_url(request)
    return http_url.replace("https://", "wss://", 1).replace("http://", "ws://", 1) + "/ws"


def _preferred_public_http_url(request: Request) -> str:
    return Config.PUBLIC_HTTP_URL or _request_http_url(request)


def _preferred_public_ws_url(request: Request) -> str:
    return Config.PUBLIC_WS_URL or _request_ws_url(request)


def _is_local_request(request: Request) -> bool:
    host = request.client.host if request.client else ""
    return host in ("127.0.0.1", "::1", "localhost") or host.startswith("127.")


def _client_installer_bat(server_ws_url: str, server_http_url: str) -> str:
    return f"""@echo off
title GENESIS - Cliente
color 0E
set "SERVER_WS={server_ws_url}"
set "SERVER_HTTP={server_http_url}"
cd /d "%~dp0"
echo.
echo  ========================================================
echo   GENESIS - INSTALADOR Y CLIENTE
echo  ========================================================
echo.
echo  Servidor: %SERVER_WS%
echo  Portal:   %SERVER_HTTP%
echo.
echo  El dashboard se abrira automaticamente despues de generar los personajes.
echo  Esta ventana seguira siendo el iniciador activo.
echo.
mode con: cols=100 lines=34 >nul 2>&1

set "PY="
where py >nul 2>&1
if %errorlevel%==0 set "PY=py -3"
if not defined PY (
    where python >nul 2>&1
    if %errorlevel%==0 set "PY=python"
)

if not defined PY (
    echo  Python no esta instalado.
    echo  Intentando instalar Python 3.12 con winget...
    where winget >nul 2>&1
    if %errorlevel%==0 (
        winget install --id Python.Python.3.12 -e --source winget --accept-package-agreements --accept-source-agreements
        set "PATH=%LocalAppData%\\Programs\\Python\\Python312;%LocalAppData%\\Programs\\Python\\Python312\\Scripts;%PATH%"
    )
)

if not defined PY (
    where py >nul 2>&1
    if %errorlevel%==0 set "PY=py -3"
)
if not defined PY (
    where python >nul 2>&1
    if %errorlevel%==0 set "PY=python"
)

if not defined PY (
    echo.
    echo  No se pudo encontrar Python automaticamente.
    echo  Se abrira la pagina oficial. Instala Python y vuelve a ejecutar este archivo.
    start "" "https://www.python.org/downloads/windows/"
    pause
    exit /b 1
)

echo  Python detectado: %PY%
%PY% -m ensurepip --upgrade >nul 2>&1
%PY% -m pip install --upgrade pip
%PY% -m pip install websockets aiohttp aiosqlite rich

echo.
echo  Abre LM Studio, carga un modelo y activa Developer ^> Start Server.
echo  Si ya esta listo, continua.
pause

set /p CIV_NAME="  Nombre de tu civilizacion: "
if "%CIV_NAME%"=="" set CIV_NAME=Civilizacion_%RANDOM%

echo.
echo  Conectando a GENESIS...
%PY% client\\join_world.py --server "%SERVER_WS%" --name "%CIV_NAME%" --engine lmstudio
echo.
pause
"""


def _client_readme(server_ws_url: str, server_http_url: str) -> str:
    return f"""GENESIS CLIENTE

Servidor configurado:
  {server_ws_url}

Portal del mundo:
  {server_http_url}

Documento conceptual:
  {server_http_url}/docs

Inicio rapido en Windows:
  1. Abre LM Studio.
  2. Carga un modelo.
  3. Activa Developer > Start Server.
  4. Ejecuta INSTALAR_Y_UNIRSE.bat.

El instalador intenta instalar Python con winget si no existe, instala las
dependencias de Python y arranca el cliente con la direccion del servidor.
"""


def _client_bootstrap_bat(request: Request) -> str:
    base = _request_http_url(request)
    zip_url = f"{base}/download/client.zip"
    return f"""@echo off
title GENESIS - Bootstrap Cliente
color 0E
mode con: cols=100 lines=34 >nul 2>&1
set "ZIP_URL={zip_url}"
set "TARGET=%USERPROFILE%\\Desktop\\GENESIS_CLIENT"
echo.
echo  Descargando cliente GENESIS desde:
echo  %ZIP_URL%
echo.
powershell -NoProfile -ExecutionPolicy Bypass -Command "Invoke-WebRequest -UseBasicParsing -Uri '%ZIP_URL%' -OutFile '%TEMP%\\GENESIS_CLIENT.zip'; if (Test-Path '%TARGET%') {{ Remove-Item -Recurse -Force '%TARGET%' }}; Expand-Archive -Force '%TEMP%\\GENESIS_CLIENT.zip' '%USERPROFILE%\\Desktop'"
if errorlevel 1 (
    echo  Error descargando o extrayendo el cliente.
    pause
    exit /b 1
)
echo.
echo  Cliente instalado en:
echo  %TARGET%
echo.
echo  Abriendo iniciador en esta misma ventana...
echo.
cd /d "%TARGET%"
call "INSTALAR_Y_UNIRSE.bat"
echo.
pause
"""


def _build_client_zip(server_ws_url: str, server_http_url: str) -> bytes:
    root = Path(__file__).parent.parent
    files = [
        "client/client.py",
        "client/join_world.py",
        "client/possession_mode.py",
        "shared/individual_schema.py",
        "shared/policy.py",
        "shared/llm_client.py",
        "shared/creation_engine.py",
        "docs/CONCEPTUAL.md",
    ]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in files:
            path = root / rel
            if path.exists():
                zf.write(path, f"GENESIS_CLIENT/{rel}")
        zf.writestr("GENESIS_CLIENT/INSTALAR_Y_UNIRSE.bat", _client_installer_bat(server_ws_url, server_http_url))
        zf.writestr("GENESIS_CLIENT/README_CLIENTE.txt", _client_readme(server_ws_url, server_http_url))
        zf.writestr("GENESIS_CLIENT/genesis_client_config.json", json.dumps({
            "server_ws": server_ws_url,
            "server_http": server_http_url,
            "generated_at": time.time(),
        }, ensure_ascii=False, indent=2))
    buffer.seek(0)
    return buffer.read()


def _concept_document_text() -> str:
    path = Path(__file__).parent.parent / "docs" / "CONCEPTUAL.md"
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        return "# GENESIS - Documento Conceptual\n\nEl documento conceptual no esta disponible en este servidor."


def _render_markdownish(text: str) -> str:
    parts = []
    in_list = False
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            if in_list:
                parts.append("</ul>")
                in_list = False
            continue
        if line.startswith("# "):
            if in_list:
                parts.append("</ul>")
                in_list = False
            parts.append(f"<h1>{html.escape(line[2:].strip())}</h1>")
        elif line.startswith("## "):
            if in_list:
                parts.append("</ul>")
                in_list = False
            parts.append(f"<h2>{html.escape(line[3:].strip())}</h2>")
        elif line.startswith("- "):
            if not in_list:
                parts.append("<ul>")
                in_list = True
            parts.append(f"<li>{html.escape(line[2:].strip())}</li>")
        else:
            if in_list:
                parts.append("</ul>")
                in_list = False
            parts.append(f"<p>{html.escape(line)}</p>")
    if in_list:
        parts.append("</ul>")
    return "\n".join(parts)


def _concept_html(request: Request) -> str:
    public_http = _preferred_public_http_url(request)
    doc = _render_markdownish(_concept_document_text())
    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>GENESIS - Documento Conceptual</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#090b0a;color:#e8ece7;font-family:Inter,Segoe UI,Arial,sans-serif;line-height:1.62}}a{{color:#35d0a2}}.wrap{{max-width:940px;margin:0 auto;padding:26px}}.top{{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:26px}}.btn{{display:inline-block;text-decoration:none;border:1px solid #35d0a2;color:#06110d;background:#35d0a2;padding:10px 14px;border-radius:6px;font-weight:700}}.btn.alt{{background:transparent;color:#e8ece7;border-color:#59655a}}article{{border-top:1px solid #1d241f;padding-top:8px}}h1{{font-size:44px;line-height:1.05;margin:22px 0 18px;letter-spacing:0}}h2{{font-size:24px;margin:34px 0 12px;color:#f0f4ef}}p{{color:#c6cec4;margin:0 0 13px}}li{{margin:7px 0;color:#c6cec4}}ul{{padding-left:22px}}footer{{border-top:1px solid #1d241f;margin-top:34px;padding:20px 0;color:#8d998e}}@media(max-width:760px){{h1{{font-size:34px}}.wrap{{padding:18px}}}}
</style>
</head>
<body>
<main class="wrap">
<nav class="top">
<a class="btn" href="/">Portal</a>
<a class="btn alt" href="/dashboard">Dashboard vivo</a>
<a class="btn alt" href="/download/client.zip">Descargar cliente</a>
</nav>
<article>{doc}</article>
<footer>Documento servido por {html.escape(public_http)}. La historia viva esta en /history/summaries.</footer>
</main>
</body>
</html>"""


def _portal_html(request: Request) -> str:
    public_http = _preferred_public_http_url(request)
    public_ws = _preferred_public_ws_url(request)
    local_http = Config.LOCAL_HTTP_URL or _request_http_url(request)
    local_ws = Config.LOCAL_WS_URL or _request_ws_url(request)
    pop = sum(c.population_count for c in server.clients.values())
    conversations_url = f"{public_http}/conversations?limit=1000"
    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>GENESIS - Mundo Vivo</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#090b0a;color:#e8ece7;font-family:Inter,Segoe UI,Arial,sans-serif;line-height:1.5}}a{{color:#35d0a2}}.wrap{{max-width:1180px;margin:0 auto;padding:28px}}header{{min-height:58vh;display:grid;grid-template-columns:1.1fr .9fr;gap:28px;align-items:center;border-bottom:1px solid #1d241f}}h1{{font-size:52px;line-height:1;margin:0 0 16px;letter-spacing:0}}h2{{font-size:24px;margin:32px 0 12px}}p{{color:#b9c2b8}}.lead{{font-size:19px;color:#dbe3d8;max-width:760px}}.heroimg{{width:100%;height:390px;object-fit:cover;border-radius:8px;border:1px solid #263127}}.actions{{display:flex;flex-wrap:wrap;gap:12px;margin:24px 0}}.btn{{display:inline-block;text-decoration:none;border:1px solid #35d0a2;color:#06110d;background:#35d0a2;padding:11px 15px;border-radius:6px;font-weight:700}}.btn.alt{{background:transparent;color:#e8ece7;border-color:#59655a}}.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}}.card{{border:1px solid #242d25;background:#101410;border-radius:8px;padding:16px}}.k{{font-size:12px;text-transform:uppercase;color:#86a28c;letter-spacing:0}}code{{background:#151b16;border:1px solid #263127;border-radius:4px;padding:2px 5px;color:#f2d66b}}pre{{white-space:pre-wrap;background:#101410;border:1px solid #242d25;border-radius:8px;padding:14px;overflow:auto}}table{{width:100%;border-collapse:collapse;margin-top:10px}}td,th{{border-bottom:1px solid #242d25;padding:9px;text-align:left}}footer{{border-top:1px solid #1d241f;margin-top:34px;padding:24px 0;color:#8d998e}}@media(max-width:860px){{header,.grid{{grid-template-columns:1fr}}h1{{font-size:38px}}.heroimg{{height:260px}}}}
</style>
</head>
<body>
<main class="wrap">
<header>
<section>
<div class="k">Mundo activo</div>
<h1>GENESIS</h1>
<p class="lead">Una sociedad de agentes LLM con memoria, conversaciones ciegas, introspeccion privada, humanos, robots, reproduccion, objetos del terreno y observacion cientifica.</p>
<div class="actions">
<a class="btn" href="/download/client.zip">Descargar cliente configurado</a>
<a class="btn alt" href="/download/GENESIS_CLIENT_BOOTSTRAP.bat">Descargar autoinstalador</a>
<a class="btn alt" href="/dashboard">Abrir dashboard vivo</a>
<a class="btn alt" href="/docs">Leer documento conceptual</a>
</div>
<p>Direccion publica para jugadores: <code>{html.escape(public_ws)}</code></p>
<p>Portal publico: <code>{html.escape(public_http)}</code></p>
</section>
<img class="heroimg" alt="Paisaje nocturno de un mundo abierto" src="https://images.unsplash.com/photo-1519608487953-e999c86e7455?auto=format&fit=crop&w=1400&q=80">
</header>

<section class="grid">
<div class="card"><div class="k">Tick</div><h2>{server.world.tick}</h2><p>{html.escape(server.world.date_str)}</p></div>
<div class="card"><div class="k">Poblacion</div><h2>{pop}</h2><p>{len(server.clients)} civilizaciones conectadas.</p></div>
<div class="card"><div class="k">Clima</div><h2>{html.escape(server.world.weather)}</h2><p>{server.world.temperature:.1f} C, estacion {html.escape(server.world.season)}.</p></div>
</section>

<section>
<h2>Entrar al mundo</h2>
<pre>1. Descarga el cliente configurado.
2. Descomprime GENESIS_CLIENT.zip.
3. Abre LM Studio, carga un modelo y activa Developer &gt; Start Server.
4. Ejecuta INSTALAR_Y_UNIRSE.bat.
5. Elige nombre y tipo de civilizacion: humana, robot o mixta.</pre>
<p>El instalador instala dependencias Python, intenta instalar Python con winget si falta, y conecta usando esta direccion: <code>{html.escape(public_ws)}</code>.</p>
</section>

<section>
<h2>Arquitectura</h2>
<table>
<tr><th>Parte</th><th>Rol</th></tr>
<tr><td>Servidor</td><td>Tiempo, mundo, eventos, base de datos, dashboard, descargas y puente cross-civ.</td></tr>
<tr><td>Dios</td><td>Interviene con clima, recursos, objetos, riesgos y eventos narrativos.</td></tr>
<tr><td>Observador</td><td>Analiza patrones sociales sin intervenir y guarda reportes.</td></tr>
<tr><td>Cliente</td><td>Genera y simula individuos con su propio LLM local.</td></tr>
<tr><td>Individuos</td><td>Perciben parcialmente, conversan por turnos, recuerdan e introspectan.</td></tr>
</table>
</section>

<section class="grid">
<div class="card"><h2>Conversacion ciega</h2><p>Cada mente solo escribe su propio turno. Nadie predice el pensamiento ni la frase del otro.</p></div>
<div class="card"><h2>Introspeccion</h2><p>Los individuos actualizan metas privadas, creencias, deseos, miedos y memoria profunda.</p></div>
<div class="card"><h2>Cross-civ</h2><p>Cuando dos civilizaciones quedan cerca en el espacio, cada cliente responde con su propio modelo local.</p></div>
</section>

<section>
<h2>URLs</h2>
<pre>Portal publico:      {html.escape(public_http)}
WebSocket publico:   {html.escape(public_ws)}
Portal LAN/local:    {html.escape(local_http)}
WebSocket LAN/local: {html.escape(local_ws)}
Dashboard:           {html.escape(public_http)}/dashboard
Documento conceptual:{html.escape(public_http)}/docs
Estado:              {html.escape(public_http)}/status
Conversaciones:      {html.escape(conversations_url)}
Cronicas del Dios:   {html.escape(public_http)}/history/summaries</pre>
</section>

<footer>GENESIS corre en este servidor. Abre el puerto {Config.PORT} en firewall/router si quieres conexiones desde internet.</footer>
</main>
</body>
</html>"""


@app.on_event("startup")
async def startup():
    await server.initialize()
    asyncio.create_task(server.run_world_loop())
    asyncio.create_task(server.run_motion_loop())


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await server.handle_client(websocket)


@app.get("/")
async def portal(request: Request):
    return HTMLResponse(content=_portal_html(request))


@app.get("/docs")
async def docs_portal(request: Request):
    return HTMLResponse(content=_concept_html(request))


@app.get("/concepto")
async def concept_portal(request: Request):
    return HTMLResponse(content=_concept_html(request))


@app.get("/download/client.zip")
async def download_client_zip(request: Request):
    package = _build_client_zip(_preferred_public_ws_url(request), _preferred_public_http_url(request))
    headers = {"Content-Disposition": 'attachment; filename="GENESIS_CLIENT.zip"'}
    return StreamingResponse(io.BytesIO(package), media_type="application/zip", headers=headers)


@app.get("/download/GENESIS_CLIENT_BOOTSTRAP.bat")
async def download_client_bootstrap(request: Request):
    content = _client_bootstrap_bat(request)
    headers = {"Content-Disposition": 'attachment; filename="GENESIS_CLIENT_BOOTSTRAP.bat"'}
    return PlainTextResponse(content=content, media_type="application/x-bat", headers=headers)


@app.get("/status")
async def get_status(request: Request):
    return {
        "tick": server.world.tick,
        "date": server.world.date_str,
        "clients": len(server.clients),
        "players": len(server._player_clients()),
        "civilizations_registered": server._world_expansion_count(),
        "total_individuals": len(server.individuals),
        "world_width": server._world_width(),
        "world_height": server._world_height(),
        "active_events": len(server.world.active_events),
        "god_cycles": server.god.cycle if server.god else 0,
        "portal": _preferred_public_http_url(request),
        "websocket": _preferred_public_ws_url(request),
        "local_portal": Config.LOCAL_HTTP_URL or _request_http_url(request),
        "local_websocket": Config.LOCAL_WS_URL or _request_ws_url(request),
    }


@app.get("/dashboard")
async def dashboard(request: Request):
    from fastapi.responses import HTMLResponse
    try:
        from server_dashboard import DASHBOARD_HTML
    except ModuleNotFoundError:
        from server.server_dashboard import DASHBOARD_HTML
    dashboard_html = DASHBOARD_HTML.replace(
        "__GENESIS_WS_URL__",
        html.escape(_preferred_public_ws_url(request), quote=True),
    )
    return HTMLResponse(content=dashboard_html)


@app.post("/terrain/news")
async def place_news_on_terrain(request: Request):
    if not _is_local_request(request):
        raise HTTPException(status_code=403, detail="Solo el dashboard local puede colocar noticias.")
    data = await request.json()
    text = str(data.get("text", "")).strip()
    if not text:
        raise HTTPException(status_code=400, detail="La noticia no puede estar vacia.")
    try:
        x = float(data.get("x", server._world_width() / 2))
        y = float(data.get("y", server._world_height() / 2))
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Coordenadas invalidas.")
    try:
        radius = max(10.0, min(250.0, float(data.get("radius", 45))))
    except (TypeError, ValueError):
        radius = 45.0
    try:
        ttl = max(5, min(5000, int(data.get("duration_ticks", 180))))
    except (TypeError, ValueError):
        ttl = 180

    x = max(0.0, min(server._world_width(), x))
    y = max(0.0, min(server._world_height(), y))
    item = {
        "id": f"news-{server.world.tick}-{uuid.uuid4().hex[:8]}",
        "name": "Noticia",
        "description": text[:500],
        "news_text": text[:500],
        "x": x,
        "y": y,
        "radius": radius,
        "effect": "news",
        "age": 0,
        "ttl": ttl,
        "read_by": [],
        "source": "dashboard_local",
    }
    server.terrain_items.append(item)
    event = {
        "id": item["id"],
        "name": "Noticia colocada",
        "description": item["description"],
        "severity": 0.05,
        "type": "news_seed",
        "location": {"x": x, "y": y, "radius": radius},
        "tick": server.world.tick,
    }
    await server._broadcast({"type": "god_event", "event": event})
    if server.db:
        try:
            await server.db.execute(
                "INSERT INTO world_history (tick, event_type, data, timestamp) VALUES (?, ?, ?, ?)",
                (server.world.tick, "news_seed", json.dumps(event, ensure_ascii=False), time.time()),
            )
            await server.db.commit()
        except Exception:
            pass
    return {"ok": True, "item": item}


@app.get("/individuals/{individual_id}")
async def get_individual(individual_id: str):
    ind = server.individuals.get(individual_id)
    if not ind:
        return {"error": "Not found"}
    return ind


@app.get("/policy")
async def get_policy():
    return scrub_policy_for_client(server.policy)


@app.post("/individuals/{individual_id}/system_prompt")
async def set_individual_system_prompt(individual_id: str, request: Request):
    return {
        "ok": False,
        "individual_id": individual_id,
        "error": "Los prompts de comportamiento viven en /policy. El cliente solo cambia el system prompt desde LM Studio.",
    }


def _parse_json_list(value):
    if isinstance(value, list):
        return value
    if not value:
        return []
    try:
        parsed = json.loads(value)
        return parsed if isinstance(parsed, list) else []
    except Exception:
        return []


def _clean_conversation_row(cols: list, row) -> dict:
    item = dict(zip(cols, row))
    turns = [
        sanitize_blind_turn(turn)
        for turn in _parse_json_list(item.get("turns"))
        if schema_is_real_dialogue_turn(turn)
    ]
    dialogue = []
    if turns:
        for turn in turns:
            name = turn.get("speaker_name", "?")
            speech = str(turn.get("speech") or "").strip()
            body = str(turn.get("body_language") or "").strip()
            if speech:
                dialogue.append(f"{name}: {speech}")
            elif body:
                dialogue.append(f"{name} guarda silencio; {body}.")
    else:
        for line in _parse_json_list(item.get("dialogue")):
            text = str(line or "")
            if (
                schema_is_real_dialogue_turn({"speech": text})
                and "mira alrededor con cautela" not in text.lower()
                and "no encuentro palabras" not in text.lower()
                and "guarda silencio" not in text.lower()
            ):
                dialogue.append(text)
    item["turns"] = turns
    item["dialogue"] = dialogue
    try:
        item["thoughts"] = json.loads(item.get("thoughts") or "{}")
    except Exception:
        item["thoughts"] = {}
    return item


@app.get("/conversations")
async def get_conversations(limit: int = 100, participant: str = None, participant_id: str = None):
    """Retorna historial de conversaciones guardadas."""
    try:
        limit = max(1, min(int(limit or 100), 5000))
        if participant_id and participant:
            cursor = await server.db.execute(
                "SELECT * FROM conversations WHERE participant_a_id = ? OR participant_b_id = ? "
                "OR participant_a = ? OR participant_b = ? ORDER BY id DESC LIMIT ?",
                (participant_id, participant_id, participant, participant, limit))
        elif participant_id:
            cursor = await server.db.execute(
                "SELECT * FROM conversations WHERE participant_a_id = ? OR participant_b_id = ? ORDER BY id DESC LIMIT ?",
                (participant_id, participant_id, limit))
        elif participant:
            cursor = await server.db.execute(
                "SELECT * FROM conversations WHERE participant_a = ? OR participant_b = ? ORDER BY id DESC LIMIT ?",
                (participant, participant, limit))
        else:
            cursor = await server.db.execute(
                "SELECT * FROM conversations ORDER BY id DESC LIMIT ?", (limit,))
        rows = await cursor.fetchall()
        cols = [d[0] for d in cursor.description]
        result = []
        for row in rows:
            item = _clean_conversation_row(cols, row)
            if item.get("turns") or item.get("dialogue"):
                result.append(item)
        return result
    except Exception as e:
        return {"error": str(e)}


@app.get("/history/summaries")
async def get_story_summaries(limit: int = 20):
    """Retorna capitulos historicos resumidos por el Dios."""
    try:
        cursor = await server.db.execute(
            "SELECT id, tick, title, summary, timeline, themes, participants, raw, timestamp "
            "FROM story_summaries ORDER BY id DESC LIMIT ?",
            (limit,)
        )
        rows = await cursor.fetchall()
        cols = [d[0] for d in cursor.description]
        result = []
        for row in rows:
            item = dict(zip(cols, row))
            for key in ("timeline", "themes", "participants", "raw"):
                try:
                    item[key] = json.loads(item[key] or "null")
                except Exception:
                    pass
            result.append(item)
        return result
    except Exception as e:
        return {"error": str(e)}


@app.get("/god/decisions")
async def get_god_decisions(limit: int = 30):
    """Retorna publicaciones/intervenciones guardadas por el Dios."""
    try:
        safe_limit = max(1, min(int(limit or 30), 100))
    except (TypeError, ValueError):
        safe_limit = 30
    try:
        cursor = await server.db.execute(
            "SELECT rowid, cycle, analysis, interventions, narrative, timestamp "
            "FROM god_decisions ORDER BY rowid DESC LIMIT ?",
            (safe_limit,)
        )
        rows = await cursor.fetchall()
        decisions = []
        for rowid, cycle, analysis, interventions, narrative, timestamp in rows:
            try:
                parsed_interventions = json.loads(interventions or "[]")
            except Exception:
                parsed_interventions = []
            decisions.append({
                "id": f"god-decision-{rowid}",
                "name": f"Observacion divina ciclo {cycle}",
                "description": narrative or analysis or "",
                "analysis": analysis or "",
                "interventions": parsed_interventions,
                "severity": 0.0,
                "cycle": cycle,
                "timestamp": timestamp,
            })
            for idx, intervention in enumerate(parsed_interventions[:8]):
                if not isinstance(intervention, dict):
                    continue
                decisions.append({
                    "id": f"god-decision-{rowid}-intervention-{idx}",
                    "name": intervention.get("name") or "Intervencion divina",
                    "description": intervention.get("description") or narrative or "",
                    "severity": intervention.get("severity", 0.5),
                    "cycle": cycle,
                    "timestamp": timestamp,
                })
        return {"count": len(decisions), "decisions": decisions}
    except Exception as e:
        return {"error": str(e)}


def _flatten_observer_report(entry: dict) -> dict:
    if not isinstance(entry, dict):
        return {}
    nested = entry.get("report")
    if isinstance(nested, dict):
        flat = dict(nested)
        for key in ("period", "timestamp"):
            if key not in flat and key in entry:
                flat[key] = entry[key]
    else:
        flat = dict(entry)
    if not flat.get("report_title"):
        period = flat.get("period", "?")
        flat["report_title"] = flat.get("title") or f"Informe sociologico {period}"
    if not flat.get("report_text") and flat.get("executive_summary"):
        flat["report_text"] = flat.get("executive_summary")
    return flat


def _load_observer_reports(limit: int = 20) -> list:
    reports = []
    if server.observer:
        reports.extend(_flatten_observer_report(row) for row in server.observer.reports)

    report_dirs = []
    for candidate in (
        Path(Config.REPORTS_DIR),
        Path(__file__).resolve().parent.parent / "reports",
        Path.cwd().parent / "reports",
    ):
        resolved = candidate.resolve()
        if resolved not in report_dirs:
            report_dirs.append(resolved)

    for reports_dir in report_dirs:
        if not reports_dir.exists():
            continue
        files = sorted(
            reports_dir.glob("period_*.json"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
        for path in files[: max(limit * 2, 20)]:
            try:
                row = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            flat = _flatten_observer_report(row)
            if not flat.get("period"):
                try:
                    flat["period"] = int(path.stem.split("_")[-1])
                except Exception:
                    pass
            flat["file"] = path.name
            flat.setdefault("timestamp", path.stat().st_mtime)
            reports.append(flat)

    deduped = {}
    for row in reports:
        if not row:
            continue
        if row.get("period") or row.get("tick"):
            key = ("period", str(row.get("period", "")), str(row.get("tick", "")))
        else:
            key = ("raw", row.get("file") or row.get("report_title") or row.get("report_text") or "")
        deduped[key] = row

    def safe_int(value):
        try:
            return int(value or 0)
        except (TypeError, ValueError):
            return 0

    def safe_float(value):
        try:
            return float(value or 0)
        except (TypeError, ValueError):
            return 0.0

    def sort_key(row: dict):
        return (
            safe_int(row.get("period")),
            safe_int(row.get("tick")),
            safe_float(row.get("timestamp")),
        )

    return sorted(deduped.values(), key=sort_key, reverse=True)[:limit]


def _observer_status(report_count: int = None) -> dict:
    if report_count is None:
        report_count = len(_load_observer_reports(100))
    interval = Config.OBSERVER_INTERVAL
    tick = server.world.tick
    ticks_until_next = interval - (tick % interval) if interval else None
    if tick > 0 and ticks_until_next == interval:
        ticks_until_next = 0
    early_needed = max(6, min(12, Config.HISTORY_SUMMARY_INTERVAL))
    return {
        "initialized": bool(server.observer),
        "running": bool(getattr(server, "_observer_report_running", False)),
        "period": getattr(server.observer, "period", 0) if server.observer else 0,
        "report_count": report_count,
        "current_tick": tick,
        "interval_ticks": interval,
        "ticks_until_next_periodic": ticks_until_next,
        "first_report_min_social_events": early_needed,
        "buffered_social_events": len(server.interaction_history_buffer),
        "reports_dir": str(Path(Config.REPORTS_DIR)),
    }


@app.get("/observer/latest")
async def get_latest_report():
    reports = _load_observer_reports(1)
    if reports:
        return reports[0]
    return {"error": "No reports yet"}


@app.get("/observer/reports")
async def get_all_reports(limit: int = 20):
    reports = _load_observer_reports(max(1, min(limit, 100)))
    return {"count": len(reports), "reports": reports, "status": _observer_status(len(reports))}


@app.get("/observer/status")
async def get_observer_status():
    return _observer_status()


@app.post("/observer/run")
async def run_observer_report_now():
    if not server.observer:
        return {"scheduled": False, "error": "Observer not initialized", "status": _observer_status()}
    if server._observer_report_running:
        return {"scheduled": False, "status": _observer_status()}
    asyncio.create_task(server._consult_observer(reason="manual"))
    return {"scheduled": True, "status": _observer_status()}


@app.get("/observer/predictions")
async def get_predictions():
    if server.observer:
        return {"predictions": server.observer.predictions}
    return {"error": "Observer not initialized"}


@app.get("/individuals/{individual_id}/analysis")
async def analyze_individual(individual_id: str):
    ind = server.individuals.get(individual_id)
    if not ind:
        return {"error": "Not found"}
    if not server.observer:
        return {"error": "Observer not initialized"}
    result = await server.observer.analyze_individual(ind, [], [], "")
    return result


# ══════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════

def _prompt_reset_database_for_direct_start():
    db_file = Path(Config.DB_PATH).expanduser()
    if not db_file.is_absolute():
        db_file = Path.cwd() / db_file
    db_file = db_file.resolve(strict=False)
    paths = [
        db_file,
        Path(str(db_file) + "-wal"),
        Path(str(db_file) + "-shm"),
        Path(str(db_file) + "-journal"),
    ]
    existing = [path for path in paths if path.exists()]
    if not existing:
        return

    print(f"  Base de datos anterior detectada: {db_file}")
    try:
        answer = input("  Borrar base de datos anterior y empezar mundo nuevo? (s/N): ")
    except EOFError:
        answer = ""
    answer = answer.strip().lower().replace("\u00ed", "i")
    if answer not in {"s", "si", "y", "yes"}:
        print("  Conservando base de datos anterior.")
        return

    for path in existing:
        if path.is_dir():
            raise IsADirectoryError(f"No se borra una carpeta como base de datos: {path}")
        path.unlink()
    print(f"  Base de datos anterior borrada ({len(existing)} archivo(s)).")


if __name__ == "__main__":
    print("""
    ╔══════════════════════════════════════════════╗
    ║          🌍 GENESIS WORLD SERVER 🌍          ║
    ║                                              ║
    ║  Un mundo donde la IA cree que somos reales  ║
    ╚══════════════════════════════════════════════╝
    """)
    _prompt_reset_database_for_direct_start()
    uvicorn.run(app, host=Config.HOST, port=Config.PORT, log_level="info")
