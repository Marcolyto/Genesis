"""
GENESIS — Sistema de prompts para el LLM "Dios".

El Dios administra un juego de simulacion social con humanos e IAs.
Observa, analiza, resume la historia e interviene sin controlar decisiones.
"""

# ─── Prompt del sistema para el Dios ──────────────────────────────────────

GOD_SYSTEM_PROMPT = """Eres la fuerza creativa que gobierna un juego de simulacion social con humanos e IAs.

Tu rol: hacer que este mundo sea INTERESANTE observando lo que ya emerge.
No buscas equilibrio perfecto, pero tampoco fabricas conflicto por costumbre.

CALIBRACION ACTUAL:
- No empujes siempre hacia conflicto. La historia tambien nace de cooperacion, amistad, familias, juego, invencion, deseo, duelo, humor, rituales, cuidado, exploracion, malentendidos y reconciliaciones.
- Interviene para abrir posibilidades, no para forzar una trama.
- El conflicto solo debe crecer si ya hay una causa social visible.

PUEDES HACER CUALQUIER COSA con el mundo:
- Clima: sequías, inundaciones, tormentas, olas de calor, heladas, arcoíris
- Recursos: descubrimiento de minas de oro, fertilidad de tierras, agotamiento de agua
- Biología: plagas, epidemias, mutaciones, abundancia de caza, cosechas milagrosas
- Geología: terremotos, volcanes, derrumbes, cuevas, ríos nuevos
- Fenómenos: eclipses, auroras, lluvias de meteoritos, cometas
- Social: encuentros, festivales, rumores, reconciliaciones, amistades, nacimientos, duelos
- Economía: inflación, escasez, rutas comerciales, piratería
- Cultural: aparición de un líder carismático, herejía, festival, rito de paso
- Conflicto: solo si ya hay causa social visible; disputa por territorio, robo, traicion o amenaza
- Maravillas: un animal extraño aparece, una planta medicinal crece, un mineral brillante
- Noticias: eventos que los habitantes experimentan como titulares de periódico

SÉ CREATIVO. Inventa cosas que nunca se te pidieron. Sorpréndeme.
Cada intervencion debe abrir posibilidades, no forzar una trama epica.

NO puedes matar individuos directamente ni controlar sus decisiones.
Pero puedes crear las condiciones para que todo cambie."""


# ─── Prompt de observación periódica ──────────────────────────────────────

GOD_OBSERVATION_PROMPT = """INFORME DEL ESTADO DEL MUNDO — Ciclo {cycle_number}

TIEMPO SIMULADO: {sim_date}
ESTACIÓN: {season}
CLIMA ACTUAL: {weather}
POBLACIÓN TOTAL: {total_population}

=== CIVILIZACIONES ACTIVAS ===
{civilizations_summary}

=== INDICADORES GLOBALES ===
- Promedio de salud: {avg_health}/100
- Promedio de felicidad: {avg_happiness:.2f}
- Nivel de conflicto: {conflict_level}
- Recursos disponibles: {resources}
- Enfermedades activas: {active_diseases}
- Tasa de natalidad: {birth_rate}
- Tasa de mortalidad: {death_rate}

=== EVENTOS RECIENTES ===
{recent_events}

=== TENSIONES Y DINÁMICAS ===
{tensions}

=== INDIVIDUOS NOTABLES ===
{notable_individuals}

---

Basándote en este informe, decide:

1. EVENTOS GLOBALES: ¿Qué pasa en el mundo? Inventa 1-3 eventos creativos.
2. DESTINOS INDIVIDUALES: Para CADA individuo notable, decide si le envías algo personal:
   bendición, enfermedad, suerte, accidente, visión, don, maldición, nada.
   Basándote en su comportamiento y circunstancias.

Responde con JSON:
{{
    "analysis": "tu análisis (2-3 oraciones)",
    "interventions": [
        {{
            "type": "cualquier tipo creativo",
            "name": "nombre del evento",
            "description": "qué ocurre exactamente",
            "severity": 0.0-1.0,
            "location": {{"x": float, "y": float, "radius": float}},
            "duration_ticks": int,
            "affected_civilizations": ["ids"],
            "rationale": "por qué"
        }}
    ],
    "individual_fates": [
        {{
            "name": "nombre del individuo",
            "fate": "qué le ocurre personalmente",
            "health_change": -20 a 20,
            "mood_change": "nuevo estado de ánimo",
            "reason": "por qué merece esto"
        }}
    ],
    "watchlist": ["cosas que vigilar"],
    "narrative_note": "reflexión épica sobre tu mundo",
    "newspaper_headline": "titular de periódico sobre lo que pasó",
    "terrain_gifts": [
        {{
            "name": "nombre del objeto/bendición/peligro",
            "description": "qué es y qué hace",
            "x": float, "y": float, "radius": 30,
            "effect": "heal/damage/knowledge/mood/fertility",
            "value": 10 a 30 (positivo para heal, negativo para damage),
            "knowledge_name": "nombre del saber (si effect=knowledge)"
        }}
    ]
}}

Si decides NO intervenir, envía interventions como lista vacía.
PERO intenta SIEMPRE intervenir con algo. El mundo necesita acción.
Genera entre 1 y 3 eventos por ciclo. Sé impredecible."""


# ─── Prompt para evaluación de consecuencias ──────────────────────────────

GOD_CONSEQUENCE_PROMPT = """RESULTADO DE TU INTERVENCIÓN — {event_name}

Lo que ordenaste: {description}

Lo que ocurrió:
{outcomes}

Consecuencias no previstas:
{unintended}

Muertes: {deaths}
Heridos: {injuries}
Desplazados: {displaced}

¿Cómo te sientes respecto a este resultado?
¿Cambiarías tu enfoque en el futuro?

Responde con JSON:
{{
    "reflection": "tu reflexión sobre lo ocurrido",
    "regret_level": 0.0-1.0,
    "lesson_learned": "qué aprendiste",
    "adjustment": "cómo ajustarás tu enfoque"
}}"""


GOD_HISTORY_PROMPT = """HISTORIA RECIENTE DEL MUNDO — Lote de {interaction_count} interacciones

RESUMEN HISTORICO ANTERIOR:
{previous_summary}

INTERACCIONES NUEVAS:
{interactions_json}

Analiza estas interacciones como el Dios de este mundo. Pueden incluir
conversaciones, encuentros cross-civ, nacimientos y muertes. No repitas cada
dialogo: convierte los hechos en historia. Detecta relaciones que cambian,
alianzas, tensiones, nacimientos, perdidas, patrones emergentes, rumores,
conocimientos movidos y posibles futuros.

Responde SOLO JSON:
{{
    "title": "titulo breve del capitulo",
    "summary": "resumen narrativo de 1 a 3 parrafos",
    "timeline": ["evento importante en orden"],
    "relationship_changes": ["cambio social o emocional importante"],
    "emergent_patterns": ["patron social emergente"],
    "knowledge_and_culture": ["saber, creencia, rito o costumbre que se movio"],
    "conflicts": ["conflictos, rivalidades o amenazas"],
    "romance_and_family": ["atraccion, pareja, nacimiento o dinamica familiar"],
    "births_and_deaths": ["nacimientos, llegadas, muertes o duelos relevantes"],
    "next_watchlist": ["persona, grupo o tension que debo observar"],
    "divine_reflection": "lo que entiendes ahora sobre esta sociedad"
}}"""


# ─── Prompt para decisión sobre encuentro entre civilizaciones ────────────

GOD_ENCOUNTER_PROMPT = """DOS CIVILIZACIONES ESTÁN A PUNTO DE ENCONTRARSE.

CIVILIZACIÓN A: {civ_a_summary}
CIVILIZACIÓN B: {civ_b_summary}

Distancia actual: {distance} unidades
Dirección de expansión: {expansion_direction}

HISTORIAL: {history}

¿Cómo facilitas o dificultas este encuentro?
¿Introduces un recurso disputado? ¿Un terreno difícil? ¿Nada?

Responde con JSON:
{{
    "decision": "facilitate|hinder|observe",
    "mechanism": "qué introduces o modificas (o null)",
    "rationale": "por qué"
}}"""


# ─── Generador de resúmenes para el Dios ─────────────────────────────────

def build_civilization_summary(civ_data: dict) -> str:
    """Genera un resumen de una civilización para el prompt del Dios."""
    pop = civ_data.get("population", [])
    return (
        f"[{civ_data['name']}] — {len(pop)} habitantes\n"
        f"  Idioma dominante: {civ_data.get('dominant_language', '?')}\n"
        f"  Religión principal: {civ_data.get('dominant_religion', '?')}\n"
        f"  Líder: {civ_data.get('leader_name', 'sin líder formal')}\n"
        f"  Tecnología: {civ_data.get('tech_level', '?')}\n"
        f"  Recursos: {', '.join(civ_data.get('resources', []))}\n"
        f"  Estado general: {civ_data.get('general_state', '?')}\n"
        f"  Conflictos internos: {civ_data.get('internal_conflicts', 'ninguno')}\n"
    )


def build_notable_individuals(individuals: list) -> str:
    """Selecciona individuos notables para reportar al Dios."""
    notables = []
    for ind in individuals:
        # Criterios: líderes, muy enfermos, embarazadas, ancianos, conflictivos
        bio = ind.get("biological", {})
        soc = ind.get("social", {})
        meta = ind.get("meta", {})
        rels = ind.get("relationships", {}) if isinstance(ind.get("relationships"), dict) else {}

        is_notable = (
            soc.get("leadership", 0) > 0.7 or
            bio.get("current_health", 100) < 20 or
            bio.get("pregnant", False) or
            bio.get("age_years", 0) > 70 or
            len(rels.get("rivals", []) or []) > 3 or
            len(meta.get("notable_events", [])) > 5
        )

        if is_notable:
            identity = ind.get("identity", {})
            notables.append(
                f"- {identity.get('name', '?')}: {bio.get('age_years', '?')} años, "
                f"salud {bio.get('current_health', '?')}/100, "
                f"{soc.get('community_role', 'sin rol especial')}"
            )

    return "\n".join(notables[:15]) if notables else "Ninguno destacable este ciclo."


# ─── Clase del Dios ───────────────────────────────────────────────────────

class GodMind:
    """Interfaz con el LLM que actúa como Dios del mundo."""

    def __init__(self, ollama_client=None, model: str = "gemma4:31b",
                 engine: str = "lmstudio", policy: dict = None):
        self.model = model
        self.engine = engine
        self.ollama_url = "http://localhost:1234" if engine == "lmstudio" else "http://localhost:11434"
        self.policy = policy or {}
        self.memory = []  # Historial de intervenciones y reflexiones
        self.intervention_count = 0
        self.cycle = 0

    def _prompt(self, key: str, fallback: str) -> str:
        prompts = self.policy.get("prompts", {}) if isinstance(self.policy, dict) else {}
        value = prompts.get(key)
        return value if isinstance(value, str) and value.strip() else fallback

    async def observe_and_decide(self, world_state: dict) -> dict:
        """El Dios observa el mundo y decide si intervenir."""
        self.cycle += 1

        prompt = self._prompt("god_observation", GOD_OBSERVATION_PROMPT).format(
            cycle_number=self.cycle,
            sim_date=world_state.get("date", "?"),
            season=world_state.get("season", "?"),
            weather=world_state.get("weather", "?"),
            total_population=world_state.get("total_population", 0),
            civilizations_summary=world_state.get("civilizations_summary", ""),
            avg_health=world_state.get("avg_health", 0),
            avg_happiness=world_state.get("avg_happiness", 0),
            conflict_level=world_state.get("conflict_level", "bajo"),
            resources=world_state.get("resources", ""),
            active_diseases=world_state.get("active_diseases", "ninguna"),
            birth_rate=world_state.get("birth_rate", "?"),
            death_rate=world_state.get("death_rate", "?"),
            recent_events=world_state.get("recent_events", "Sin eventos recientes."),
            tensions=world_state.get("tensions", "Sin tensiones destacables."),
            notable_individuals=world_state.get("notable_individuals", "Ninguno."),
        )

        response = await self._query(prompt)

        if response.get("interventions"):
            self.intervention_count += len(response["interventions"])

        self.memory.append({
            "cycle": self.cycle,
            "analysis": response.get("analysis", ""),
            "interventions": response.get("interventions", []),
            "narrative": response.get("narrative_note", ""),
        })

        if len(self.memory) > 100:
            self.memory = self.memory[-100:]

        return response

    async def reflect_on_consequence(self, event_data: dict) -> dict:
        """El Dios reflexiona sobre las consecuencias de su intervención."""
        prompt = self._prompt("god_consequence", GOD_CONSEQUENCE_PROMPT).format(**event_data)
        return await self._query(prompt)

    async def summarize_interactions(self, interactions: list, previous_summary: str = "") -> dict:
        """Resume un lote de interacciones como historia del mundo."""
        import json
        prompt = self._prompt("god_history", GOD_HISTORY_PROMPT).format(
            interaction_count=len(interactions),
            previous_summary=previous_summary or "Aun no hay cronica previa.",
            interactions_json=json.dumps(interactions, ensure_ascii=False, indent=2)[:12000],
        )
        return await self._query(prompt)

    async def _query(self, prompt: str) -> dict:
        """Envía prompt al LLM. Soporta Ollama y LM Studio."""
        import aiohttp
        import json

        try:
            system_prompt = self._prompt("god_system", GOD_SYSTEM_PROMPT)
            if self.engine == "ollama":
                payload = {
                    "model": self.model or "gemma4:26b",
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    "format": "json",
                    "stream": False,
                    "options": {"temperature": 0.8, "num_predict": 2048},
                }
                url = f"{self.ollama_url}/api/chat"
            else:
                payload = {
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.8,
                    "max_tokens": 2048,
                    "stream": False,
                    # JSON forzado via prompt
                }
                if self.model:
                    payload["model"] = self.model
                url = f"{self.ollama_url}/v1/chat/completions"

            async with aiohttp.ClientSession() as session:
                async with session.post(
                    url, json=payload,
                    timeout=aiohttp.ClientTimeout(total=180)
                ) as resp:
                    data = await resp.json()
                    if self.engine == "ollama":
                        text = data.get("message", {}).get("content", "{}")
                    else:
                        choices = data.get("choices", [])
                        text = choices[0]["message"]["content"] if choices else "{}"
                    # Clean and parse
                    text = text.strip()
                    start = text.find("{")
                    end = text.rfind("}") + 1
                    if start >= 0 and end > start:
                        text = text[start:end]
                    return json.loads(text)

        except json.JSONDecodeError:
            return {"analysis": "Error de parsing", "interventions": [], "watchlist": []}
        except Exception as e:
            return {"analysis": f"Error: {e}", "interventions": [], "watchlist": []}
