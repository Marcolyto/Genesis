"""
GENESIS — Motor de Creación.

Permite a los individuos concebir, diseñar y fabricar objetos nuevos
en el mundo. El LLM genera la especificación funcional del objeto,
que se instancia como entidad interactuable en la simulación.

Flujo:
1. Individuo tiene NECESIDAD + CONOCIMIENTO suficiente
2. LLM genera IDEA (concepto del objeto)
3. LLM genera BLUEPRINT (especificación técnica)
4. Motor valida que los RECURSOS estén disponibles
5. Objeto se FABRICA y existe en el mundo
6. Otros pueden USAR, MEJORAR o COPIAR el objeto
"""

import json
import uuid
import logging
from typing import Optional
from enum import Enum

logger = logging.getLogger("genesis-creation")


# ─── Categorías de objetos creables ───────────────────────────────────

class ObjectCategory(str, Enum):
    TOOL = "tool"                  # Hacha, arado, bisturí
    STRUCTURE = "structure"        # Casa, puente, acueducto
    VEHICLE = "vehicle"            # Carro, bote, explorador
    MACHINE = "machine"            # Molino, forja, imprenta
    WEAPON = "weapon"              # Espada, arco, catapulta
    MEDICINE = "medicine"          # Pócima, vendaje, vacuna
    ART = "art"                    # Escultura, libro, instrumento
    INFRASTRUCTURE = "infrastructure"  # Camino, canal, puerto
    CLOTHING = "clothing"          # Armadura, ropa térmica
    CONTAINER = "container"        # Almacén, vasija, cofre
    COMMUNICATION = "communication"  # Señales, palomas, telégrafo
    ENERGY = "energy"              # Molino de viento, panel (robots)
    UNKNOWN = "unknown"            # Cosas que el LLM inventa sin categoría


# ─── Esquema de un objeto del mundo ───────────────────────────────────

OBJECT_SCHEMA = {
    "identity": {
        "id": "uuid",
        "name": "str — nombre del objeto",
        "description": "str — descripción funcional",
        "category": "ObjectCategory",
        "creator_id": "uuid — quién lo creó",
        "creator_name": "str",
        "creation_tick": "int",
        "blueprint_id": "uuid — referencia al blueprint",
    },
    "physical": {
        "x": "float — posición en el mundo",
        "y": "float — posición en el mundo",
        "size": "str — small/medium/large/massive",
        "weight_kg": "float",
        "durability": "float 0-100 — resistencia actual",
        "max_durability": "float",
        "material": "str — material principal",
        "portable": "bool — si puede cargarse",
        "color": "str",
    },
    "functional": {
        "primary_function": "str — función principal",
        "secondary_functions": "list[str]",
        "speed_bonus": "float — bonificación de velocidad (vehículos)",
        "capacity": "int — cuántas personas/objetos caben",
        "damage": "float — daño que causa (armas)",
        "healing": "float — curación que provee (medicina)",
        "protection": "float — protección que ofrece",
        "production_rate": "float — qué tan rápido produce (máquinas)",
        "energy_cost": "float — energía que consume por uso",
        "range": "float — alcance en km",
        "requires_skill": "str — habilidad mínima para usar",
        "requires_skill_level": "float 0-1",
        "fuel_type": "str or null — qué combustible usa",
        "fuel_consumption": "float — consumo por tick de uso",
    },
    "social": {
        "owner_id": "uuid — propietario actual",
        "users": "list[uuid] — quiénes lo han usado",
        "fame": "float 0-1 — qué tan conocido es",
        "trade_value": "float — valor de intercambio",
        "cultural_significance": "str or null — significado cultural",
    },
    "evolution": {
        "version": "int — número de mejora",
        "parent_object_id": "uuid or null — objeto del que evolucionó",
        "improvements": "list[str] — mejoras aplicadas",
        "knowledge_required": "list[str] — saberes necesarios para crearlo",
        "can_be_improved": "bool",
        "improvement_suggestions": "list[str] — posibles mejoras futuras",
    },
    "meta": {
        "exists": "bool",
        "destroyed_tick": "int or null",
        "destruction_cause": "str or null",
        "llm_raw_spec": "str — especificación original del LLM",
    }
}


# ─── Prompts ──────────────────────────────────────────────────────────

IDEATION_PROMPT = """Eres {name}, {entity_type} con estas habilidades y conocimientos:

HABILIDADES: {skills}
CONOCIMIENTO: {knowledge}
RECURSOS DISPONIBLES EN LA ZONA: {available_resources}

TU SITUACIÓN ACTUAL:
{situation}

TU NECESIDAD:
{need}

Basándote en lo que SABES y lo que TIENES disponible, ¿puedes concebir
un objeto, herramienta, estructura o máquina que resuelva tu necesidad?

REGLAS:
- No asumas una edad historica fija ni estetica medieval. La tecnologia posible
  depende del conocimiento real del individuo y de los recursos disponibles.
- Solo puedes crear algo que tu conocimiento permita. Un agricultor
  sin conocimiento de metalurgia NO puede concebir objetos de metal.
- Debes usar recursos que existan en tu entorno.
- La complejidad debe ser realista para tu nivel tecnologico, conocimiento
  personal y recursos cercanos.
- Si NO puedes concebir nada útil con tu conocimiento actual, di "null".

Responde SOLO con JSON:
{{
    "can_create": true/false,
    "idea": {{
        "name": "Nombre del objeto",
        "description": "Qué es y para qué sirve (2-3 oraciones)",
        "category": "tool|structure|vehicle|machine|weapon|medicine|art|infrastructure|clothing|container|communication|energy",
        "inspiration": "Qué conocimiento o experiencia te dio la idea",
        "feasibility": 0.0-1.0 (qué tan realista es construirlo)
    }} or null,
    "reason_if_no": "Por qué no puedes crear nada (si can_create es false)"
}}"""


BLUEPRINT_PROMPT = """Eres {name}, y has concebido esta idea:

IDEA: {idea_name}
DESCRIPCIÓN: {idea_description}

TU CONOCIMIENTO RELEVANTE: {relevant_knowledge}
RECURSOS DISPONIBLES: {available_resources}
TU NIVEL DE HABILIDAD EN CONSTRUCCIÓN: {crafting_skill:.1f}/1

Ahora diseña el blueprint técnico. Sé detallado y realista.

Responde SOLO con JSON:
{{
    "name": "{idea_name}",
    "description": "Descripción técnica detallada",
    "category": "{category}",

    "materials_needed": [
        {{"resource": "nombre", "quantity": float, "purpose": "para qué"}}
    ],

    "construction_steps": [
        "Paso 1: ...",
        "Paso 2: ...",
        "Paso 3: ..."
    ],

    "estimated_build_time_hours": int,
    "builders_needed": int,

    "physical": {{
        "size": "small|medium|large|massive",
        "weight_kg": float,
        "material": "material principal",
        "portable": true/false,
        "durability": 0-100,
        "color": "color predominante"
    }},

    "functional": {{
        "primary_function": "función principal",
        "secondary_functions": ["otras funciones"],
        "speed_bonus": float or 0 (si es vehículo),
        "capacity": int or 0 (personas u objetos),
        "damage": float or 0 (si es arma),
        "healing": float or 0 (si es medicina),
        "protection": float or 0 (si protege),
        "production_rate": float or 0 (si produce algo),
        "energy_cost": float (energía por uso),
        "range": float (alcance en km),
        "requires_skill": "habilidad necesaria para usar",
        "requires_skill_level": 0.0-1.0,
        "fuel_type": "tipo de combustible o null",
        "fuel_consumption": float or 0
    }},

    "knowledge_required": ["saberes necesarios para replicar esto"],
    "improvement_suggestions": ["posibles mejoras futuras"],
    "side_effects": ["efectos secundarios o riesgos"],
    "cultural_note": "significado cultural o social de esta creación"
}}"""


IMPROVEMENT_PROMPT = """Eres {name}. Existe este objeto en el mundo:

OBJETO: {object_name}
DESCRIPCIÓN: {object_description}
VERSIÓN ACTUAL: v{version}
MEJORAS PREVIAS: {previous_improvements}

TU CONOCIMIENTO: {knowledge}
TU HABILIDAD RELEVANTE: {skill_level:.1f}/1

¿Puedes mejorar este objeto? Piensa en:
- Hacerlo más eficiente
- Más duradero
- Añadir funciones
- Reducir costos de operación
- Hacerlo más seguro

Responde SOLO con JSON:
{{
    "can_improve": true/false,
    "improvement": {{
        "name": "Nombre de la mejora",
        "description": "Qué cambia exactamente",
        "stat_changes": {{
            "durability_change": float,
            "speed_bonus_change": float,
            "capacity_change": int,
            "energy_cost_change": float,
            "range_change": float
        }},
        "materials_needed": [{{"resource": "str", "quantity": float}}],
        "new_functions": ["funciones añadidas"],
        "build_time_hours": int,
        "knowledge_created": "nuevo saber generado por esta mejora (o null)"
    }} or null
}}"""


# ─── Motor de Creación ────────────────────────────────────────────────

class CreationEngine:
    """
    Motor que permite a los individuos crear objetos nuevos en el mundo.
    """

    def __init__(self, ollama_url: str = "http://localhost:11434",
                 model: str = "gemma4:26b"):
        self.ollama_url = ollama_url
        self.model = model
        self.world_objects: dict = {}      # Todos los objetos por ID
        self.blueprints: dict = {}         # Blueprints por ID
        self.creation_history: list = []   # Historial de creaciones

    async def attempt_creation(self, individual: dict,
                                need: str,
                                available_resources: list,
                                world_context: str = "") -> dict:
        """
        Un individuo intenta crear algo basado en una necesidad.
        Retorna el resultado del intento.
        """
        identity = individual.get("identity", {})
        etype = "entidad sintética" if individual.get("type") == "robot" else "ser humano"

        # Fase 1: Ideación
        idea_result = await self._ideate(individual, need, available_resources, etype)

        if not idea_result.get("can_create"):
            return {
                "success": False,
                "phase": "ideation",
                "reason": idea_result.get("reason_if_no", "No pudo concebir nada"),
            }

        idea = idea_result["idea"]
        logger.info(f"💡 {identity.get('name', '?')} concibió: {idea['name']} — {idea['description']}")

        # Fase 2: Blueprint
        blueprint = await self._design_blueprint(individual, idea, available_resources)

        if not blueprint:
            return {
                "success": False,
                "phase": "blueprint",
                "reason": "No pudo diseñar el blueprint",
                "idea": idea,
            }

        blueprint_id = str(uuid.uuid4())
        self.blueprints[blueprint_id] = blueprint
        logger.info(f"📐 Blueprint diseñado: {blueprint.get('name', '?')} ({len(blueprint.get('construction_steps', []))} pasos)")

        # Fase 3: Validar recursos
        materials = blueprint.get("materials_needed", [])
        resource_check = self._check_resources(materials, available_resources)

        if not resource_check["sufficient"]:
            return {
                "success": False,
                "phase": "resources",
                "reason": f"Faltan recursos: {resource_check['missing']}",
                "idea": idea,
                "blueprint": blueprint,
                "blueprint_id": blueprint_id,
            }

        # Fase 4: Fabricar
        obj = self._instantiate_object(blueprint, individual, blueprint_id)
        self.world_objects[obj["identity"]["id"]] = obj
        self.creation_history.append({
            "creator": identity.get("name", "?"),
            "object": obj["identity"]["name"],
            "category": obj["identity"]["category"],
            "tick": individual.get("meta", {}).get("last_updated_tick", 0),
        })

        logger.info(f"🔨 ¡FABRICADO! {obj['identity']['name']} por {identity.get('name', '?')}")

        return {
            "success": True,
            "phase": "complete",
            "object": obj,
            "blueprint_id": blueprint_id,
            "build_time": blueprint.get("estimated_build_time_hours", 1),
            "knowledge_created": blueprint.get("knowledge_required", []),
        }

    async def attempt_improvement(self, individual: dict,
                                   object_id: str) -> dict:
        """Un individuo intenta mejorar un objeto existente."""
        obj = self.world_objects.get(object_id)
        if not obj:
            return {"success": False, "reason": "Objeto no encontrado"}

        result = await self._improve(individual, obj)

        if not result.get("can_improve"):
            return {"success": False, "reason": "No pudo concebir mejora"}

        improvement = result["improvement"]

        # Aplicar mejoras
        func = obj.get("functional", {})
        changes = improvement.get("stat_changes", {})
        if changes.get("durability_change"):
            obj["physical"]["durability"] = min(100, obj["physical"].get("durability", 50) + changes["durability_change"])
        if changes.get("speed_bonus_change"):
            func["speed_bonus"] = func.get("speed_bonus", 0) + changes["speed_bonus_change"]
        if changes.get("capacity_change"):
            func["capacity"] = func.get("capacity", 0) + changes["capacity_change"]
        if changes.get("range_change"):
            func["range"] = func.get("range", 0) + changes["range_change"]

        # Actualizar metadata
        evo = obj.setdefault("evolution", {})
        evo["version"] = evo.get("version", 1) + 1
        evo.setdefault("improvements", []).append(improvement["name"])

        # Nuevo conocimiento generado por la mejora
        new_knowledge = improvement.get("knowledge_created")
        if new_knowledge:
            individual.setdefault("knowledge", []).append(new_knowledge)

        logger.info(f"⬆️ {obj['identity']['name']} mejorado a v{evo['version']}: {improvement['name']}")

        return {
            "success": True,
            "improvement": improvement,
            "new_version": evo["version"],
            "new_knowledge": new_knowledge,
        }

    def get_objects_near(self, x: float, y: float, radius: float) -> list:
        """Objetos cercanos a una posición."""
        result = []
        for oid, obj in self.world_objects.items():
            if not obj.get("meta", {}).get("exists", True):
                continue
            ox = obj.get("physical", {}).get("x", 0)
            oy = obj.get("physical", {}).get("y", 0)
            if (ox - x) ** 2 + (oy - y) ** 2 <= radius ** 2:
                result.append(obj)
        return result

    def use_object(self, entity: dict, object_id: str) -> dict:
        """Una entidad usa un objeto. Desgasta durabilidad."""
        obj = self.world_objects.get(object_id)
        if not obj or not obj.get("meta", {}).get("exists", True):
            return {"success": False, "reason": "Objeto no disponible"}

        func = obj.get("functional", {})
        req_skill = func.get("requires_skill", "")
        req_level = func.get("requires_skill_level", 0)

        if req_skill:
            entity_skill = entity.get("skills", {}).get(req_skill, 0)
            if entity_skill < req_level:
                return {"success": False, "reason": f"Necesitas {req_skill} >= {req_level:.1f}"}

        # Desgaste
        phys = obj.get("physical", {})
        phys["durability"] = max(0, phys.get("durability", 50) - 0.5)
        if phys["durability"] <= 0:
            obj["meta"]["exists"] = False
            obj["meta"]["destruction_cause"] = "desgaste por uso"
            return {"success": True, "object_destroyed": True, "reason": "El objeto se rompió por desgaste"}

        # Registrar uso
        soc = obj.setdefault("social", {})
        soc.setdefault("users", [])
        eid = entity.get("identity", {}).get("id", "")
        if eid not in soc["users"]:
            soc["users"].append(eid)

        return {"success": True, "effects": func}

    # ── LLM Calls ─────────────────────────────────────────────────────

    async def _ideate(self, individual, need, resources, etype):
        skills_str = json.dumps(individual.get("skills", {}), ensure_ascii=False)
        knowledge_str = ", ".join(individual.get("knowledge", [])) or "básico"

        prompt = IDEATION_PROMPT.format(
            name=individual.get("identity", {}).get("name", "?"),
            entity_type=etype,
            skills=skills_str,
            knowledge=knowledge_str,
            available_resources=", ".join(resources),
            situation=individual.get("location", {}).get("current_activity", "en su zona"),
            need=need,
        )
        return await self._query(prompt)

    async def _design_blueprint(self, individual, idea, resources):
        prompt = BLUEPRINT_PROMPT.format(
            name=individual.get("identity", {}).get("name", "?"),
            idea_name=idea["name"],
            idea_description=idea["description"],
            category=idea["category"],
            relevant_knowledge=", ".join(individual.get("knowledge", [])),
            available_resources=", ".join(resources),
            crafting_skill=individual.get("skills", {}).get("crafting", 0.3),
        )
        return await self._query(prompt)

    async def _improve(self, individual, obj):
        prompt = IMPROVEMENT_PROMPT.format(
            name=individual.get("identity", {}).get("name", "?"),
            object_name=obj["identity"]["name"],
            object_description=obj["identity"].get("description", ""),
            version=obj.get("evolution", {}).get("version", 1),
            previous_improvements=", ".join(obj.get("evolution", {}).get("improvements", [])) or "ninguna",
            knowledge=", ".join(individual.get("knowledge", [])),
            skill_level=individual.get("skills", {}).get("crafting", 0.3),
        )
        return await self._query(prompt)

    def _check_resources(self, materials, available):
        available_set = set(r.lower() for r in available)
        missing = []
        for mat in materials:
            if mat.get("resource", "").lower() not in available_set:
                missing.append(mat["resource"])
        return {"sufficient": len(missing) == 0, "missing": missing}

    def _instantiate_object(self, blueprint, creator, blueprint_id):
        creator_loc = creator.get("location", {})
        return {
            "identity": {
                "id": str(uuid.uuid4()),
                "name": blueprint.get("name", "Objeto desconocido"),
                "description": blueprint.get("description", ""),
                "category": blueprint.get("category", "unknown"),
                "creator_id": creator.get("identity", {}).get("id", ""),
                "creator_name": creator.get("identity", {}).get("name", ""),
                "creation_tick": creator.get("meta", {}).get("last_updated_tick", 0),
                "blueprint_id": blueprint_id,
            },
            "physical": {
                "x": creator_loc.get("x", 0),
                "y": creator_loc.get("y", 0),
                **blueprint.get("physical", {}),
                "max_durability": blueprint.get("physical", {}).get("durability", 50),
            },
            "functional": blueprint.get("functional", {}),
            "social": {
                "owner_id": creator.get("identity", {}).get("id", ""),
                "users": [],
                "fame": 0,
                "trade_value": 10,
                "cultural_significance": blueprint.get("cultural_note"),
            },
            "evolution": {
                "version": 1,
                "parent_object_id": None,
                "improvements": [],
                "knowledge_required": blueprint.get("knowledge_required", []),
                "can_be_improved": True,
                "improvement_suggestions": blueprint.get("improvement_suggestions", []),
            },
            "meta": {
                "exists": True,
                "destroyed_tick": None,
                "destruction_cause": None,
                "llm_raw_spec": json.dumps(blueprint, ensure_ascii=False),
            },
        }

    async def _query(self, prompt):
        import aiohttp
        try:
            payload = {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "format": "json",
                "stream": False,
                "options": {"temperature": 0.85, "num_predict": 2048},
            }
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.ollama_url}/api/chat",
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=120)
                ) as resp:
                    data = await resp.json()
                    text = data.get("message", {}).get("content", "{}")
                    return json.loads(text)
        except Exception as e:
            logger.error(f"Error en CreationEngine: {e}")
            return {"can_create": False, "reason_if_no": str(e)}


# ─── Ejemplo de uso ──────────────────────────────────────────────────

EXAMPLE_SCENARIO = """
ESCENARIO: Un robot explorador necesita cubrir más territorio.

Individuo:
  Nombre: ORION-472
  Tipo: robot
  Conocimiento: [Metalurgia básica, Cartografía, Análisis de patrones, Ingeniería mecánica]
  Habilidades: crafting=0.7, navigation=0.9
  Necesidad: "Necesito explorar zonas lejanas pero mi velocidad es limitada"
  Recursos disponibles: [hierro, madera, piedra, cuero, agua]

Resultado esperado:
  Fase 1 (Ideación): ORION-472 concibe un "Vehículo explorador de tracción mecánica"
  Fase 2 (Blueprint): Especificación con materiales, pasos, propiedades funcionales
  Fase 3 (Recursos): Verifica que hierro + madera + cuero están disponibles
  Fase 4 (Fabricación): El vehículo existe en el mundo con speed_bonus=3.0,
                         capacity=2, range=50km, fuel_type="energía mecánica"

Luego otro individuo con conocimiento de "Aleaciones" podría MEJORAR el vehículo:
  - Mejora: "Chasis de aleación reforzada"
  - durability +20, weight -15%
  - Nuevo conocimiento creado: "Ingeniería vehicular con aleaciones"
"""

if __name__ == "__main__":
    print(EXAMPLE_SCENARIO)
    print("\nPara usar: integrar CreationEngine en el client.py")
    print("engine = CreationEngine()")
    print("result = await engine.attempt_creation(individual, need, resources)")
