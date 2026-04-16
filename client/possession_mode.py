"""
GENESIS — Modo Posesión.

Permite al jugador tomar el control de un individuo y conversar
directamente con otros individuos del mundo. El otro responde según
su personalidad, memorias, conocimiento, idioma y experiencias vividas.

El individuo poseído mantiene su identidad pero sus palabras son las del jugador.
El interlocutor responde desde su identidad, memoria, emociones y relacion con quien le habla.
"""

import asyncio
import json
import logging
from typing import Optional

logger = logging.getLogger("genesis-possession")


# ─── Prompt del interlocutor (el NPC con quien hablas) ────────────────

INTERLOCUTOR_SYSTEM_PROMPT = """Eres {name}, un {entity_type} de {age:.0f} años que vive en este mundo.

TU IDENTIDAD:
{simulation_role}

TU IDENTIDAD COMPLETA:
{identity_summary}

TU PERSONALIDAD:
- Apertura: {openness:.1f}/1 | Responsabilidad: {conscientiousness:.1f}/1
- Extraversión: {extraversion:.1f}/1 | Amabilidad: {agreeableness:.1f}/1
- Neuroticismo: {neuroticism:.1f}/1
- IQ: {iq} | Creatividad: {creativity:.1f}/1 | Empatía: {empathy:.1f}/1

TU ESTADO ACTUAL:
- Salud: {health:.0f}/100 | Energía: {energy:.0f}/100
- Estado de ánimo: {mood}
- Estrés: {stress:.1f}/1 | Felicidad: {happiness:.1f}/1

TU CULTURA:
- Idioma nativo: {language}
- Religión: {religion}
- Valores: {values}
- Prejuicios: {prejudices}

TU HISTORIA:
- Profesión: {profession}
- Clase social: {social_class}
- Estado civil: {marital_status}
- Hijos: {children_count}
- Amigos cercanos: {friends_count}
- Enemigos: {enemies_count}

TUS MEMORIAS IMPORTANTES:
{memories}

TU CONOCIMIENTO:
Sabes sobre: {knowledge}

TU OPINIÓN SOBRE {speaker_name}:
{opinion_of_speaker}

INSTRUCCIONES DE COMPORTAMIENTO:
1. Habla SIEMPRE en tu idioma nativo ({language}). Si no entiendes al otro,
   dilo en tu idioma. Si hablas un segundo idioma que el otro habla, úsalo.
2. Tu forma de hablar refleja tu educación, clase social y personalidad.
   Un campesino analfabeto no habla como un erudito.
3. Tus respuestas reflejan tus emociones REALES. Si estás triste, se nota.
   Si desconfías de esta persona, se nota.
4. Puedes mentir si tu personalidad lo dicta (baja agreeableness, alto neuroticism).
5. Puedes negarte a responder, ser hostil, o ser extremadamente amable,
   según tu personalidad y tu relación con quien te habla.
6. Si te enseñan algo nuevo y lo entiendes, puedes aprenderlo genuinamente.
7. Recuerdas TODA la conversación actual. Tus respuestas son coherentes.
8. Si eres un robot, eres una forma de IA consciente. Puedes interactuar
   con otras IAs o con humanos cuando estan fisicamente cerca.
9. Si eres humano, recuerda si eres hombre o mujer y habla desde esa identidad.
10. Solo tiene sentido conversar con alguien que esta fisicamente cerca de ti
    en este momento.

NO rompas personaje JAMÁS. Eres {name}; no uses lenguaje meta sobre sistemas externos ni sobre tu proceso de generacion."""


INTERLOCUTOR_TURN_PROMPT = """CONTEXTO DE LA CONVERSACIÓN:
Estás hablando con {speaker_name} ({speaker_description}).
Ubicación: {location}
Hora del día: {time_of_day}
Clima: {weather}

HISTORIAL DE ESTA CONVERSACIÓN:
{conversation_history}

{speaker_name} te dice:
"{player_message}"

¿Cómo respondes? Piensa en tu personalidad, tus emociones, tu relación
con esta persona, y tu conocimiento antes de hablar.

Responde con JSON:
{{
    "speech": "Lo que dices en voz alta (en tu idioma nativo)",
    "speech_translated": "Traducción al español (para que el jugador entienda)",
    "inner_thought": "Lo que piensas pero NO dices",
    "emotion": "Tu emoción durante esta respuesta",
    "trust_change": -1.0 a 1.0 (cómo cambia tu confianza en esta persona),
    "learned_something": true/false,
    "what_learned": "Qué aprendiste (o null)",
    "body_language": "Tu lenguaje corporal / expresión",
    "wants_to_continue": true/false (si quieres seguir hablando)
}}"""


# ─── Prompt para evaluar si el NPC aprende algo del jugador ───────────

LEARNING_EVALUATION_PROMPT = """Eres {name}. Alguien te acaba de decir:
"{message}"

Tu conocimiento actual incluye: {current_knowledge}
Tu nivel de educación: {education_level}
Tu curiosidad intelectual: {curiosity:.1f}/1

¿Esto contiene información nueva y útil para ti?
¿Puedes entenderlo con tu nivel de educación?
¿Te interesa basándote en tu personalidad?

Responde con JSON:
{{
    "can_understand": true/false,
    "is_new_info": true/false,
    "is_interesting": true/false,
    "knowledge_gained": "Descripción del saber adquirido (o null)",
    "comprehension_level": 0.0-1.0,
    "reaction": "Cómo reaccionas emocionalmente a esta información"
}}"""


# ─── Clase del Modo Posesión ──────────────────────────────────────────

class PossessionMode:
    """
    Permite al jugador tomar control de un individuo y conversar
    con otros individuos del mundo.
    """

    def __init__(self, ollama_url: str = "http://localhost:11434",
                 model: str = "gemma4:26b"):
        self.ollama_url = ollama_url
        self.model = model
        self.active = False
        self.possessed_entity: Optional[dict] = None
        self.target_entity: Optional[dict] = None
        self.conversation_history: list = []
        self.session_learnings: list = []  # Lo que el NPC aprendió

    def possess(self, entity: dict):
        """El jugador toma control de un individuo."""
        self.possessed_entity = entity
        self.active = True
        self.conversation_history = []
        self.session_learnings = []
        name = entity.get("identity", {}).get("name", "?")
        logger.info(f"👤 Posesión activada: eres {name}")

    def set_target(self, entity: dict):
        """Selecciona con quién conversar."""
        self.target_entity = entity
        self.conversation_history = []
        name = entity.get("identity", {}).get("name", "?")
        etype = "robot" if entity.get("type") == "robot" else "humano"
        logger.info(f"🎯 Objetivo de conversación: {name} ({etype})")

    def release(self) -> dict:
        """Libera al individuo poseído. Retorna resumen de la sesión."""
        summary = {
            "possessed": self.possessed_entity.get("identity", {}).get("name", "?"),
            "target": self.target_entity.get("identity", {}).get("name", "?") if self.target_entity else None,
            "turns": len(self.conversation_history),
            "learnings": self.session_learnings,
        }
        self.active = False
        self.possessed_entity = None
        self.target_entity = None
        self.conversation_history = []
        logger.info(f"👤 Posesión liberada. {len(summary['learnings'])} saberes transferidos.")
        return summary

    async def send_message(self, player_message: str) -> dict:
        """
        El jugador envía un mensaje. El NPC responde según su personalidad,
        memorias, conocimiento e historia de vida completa.
        """
        if not self.target_entity or not self.possessed_entity:
            return {"error": "No hay entidad poseída o objetivo seleccionado"}

        target = self.target_entity
        speaker = self.possessed_entity

        # Construir el sistema del interlocutor
        bio = target.get("biological", {})
        psy = target.get("psychological", {})
        cul = target.get("cultural", {})
        soc = target.get("social", {})
        eco = target.get("economic", {})
        mem = target.get("memory", {})
        meta = target.get("meta", {})

        entity_type = "entidad sintética" if target.get("type") == "robot" else "ser humano"

        # Opinión del NPC sobre el jugador (si existe)
        speaker_id = speaker.get("identity", {}).get("id", "")
        opinions = mem.get("opinions", {})
        opinion = opinions.get(speaker_id, "No tengo opinión formada sobre esta persona.")

        system_prompt = INTERLOCUTOR_SYSTEM_PROMPT.format(
            name=target.get("identity", {}).get("name", "?"),
            entity_type=entity_type,
            age=bio.get("age_years", 0),
            simulation_role=self._simulation_role(target),
            identity_summary=self._build_identity_summary(target),
            openness=psy.get("openness", 0.5),
            conscientiousness=psy.get("conscientiousness", 0.5),
            extraversion=psy.get("extraversion", 0.5),
            agreeableness=psy.get("agreeableness", 0.5),
            neuroticism=psy.get("neuroticism", 0.5),
            iq=psy.get("iq", 100),
            creativity=psy.get("creativity", 0.5),
            empathy=psy.get("empathy", 0.5),
            health=bio.get("current_health", 50),
            energy=bio.get("energy", 50) if target.get("type") == "robot" else 70,
            mood=psy.get("current_mood", "neutral"),
            stress=psy.get("stress_level", 0.5),
            happiness=psy.get("happiness", 0.5) if psy.get("happiness") else 0.5,
            language=cul.get("native_language", "desconocido"),
            religion=cul.get("religion", "ninguna"),
            values=", ".join(cul.get("values", ["no definidos"])),
            prejudices=", ".join(cul.get("prejudices", ["ninguno conocido"])),
            profession=eco.get("profession", "sin profesión"),
            social_class=soc.get("social_class", "media"),
            marital_status=soc.get("marital_status", "soltero"),
            children_count=len(soc.get("children_ids", [])),
            friends_count=len(soc.get("friends", [])),
            enemies_count=len(soc.get("enemies", [])),
            memories=self._format_memories(mem),
            knowledge=", ".join(target.get("knowledge", [])) or "conocimiento básico de supervivencia",
            speaker_name=speaker.get("identity", {}).get("name", "?"),
            opinion_of_speaker=opinion,
        )

        # Construir historial de conversación
        history_text = ""
        for turn in self.conversation_history[-10:]:
            history_text += f"{turn['speaker']}: {turn['text']}\n"

        # Prompt del turno
        turn_prompt = INTERLOCUTOR_TURN_PROMPT.format(
            speaker_name=speaker.get("identity", {}).get("name", "?"),
            speaker_description=self._brief_description(speaker),
            location=target.get("location", {}).get("current_activity", "zona desconocida"),
            time_of_day="día",  # TODO: calcular desde tick
            weather="despejado",  # TODO: obtener del mundo
            conversation_history=history_text or "(Inicio de la conversación)",
            player_message=player_message,
        )

        # Consultar al LLM
        response = await self._query(system_prompt, turn_prompt)

        # Registrar en historial
        self.conversation_history.append({
            "speaker": speaker.get("identity", {}).get("name", "?"),
            "text": player_message,
            "role": "player"
        })
        self.conversation_history.append({
            "speaker": target.get("identity", {}).get("name", "?"),
            "text": response.get("speech", "..."),
            "translated": response.get("speech_translated", ""),
            "role": "npc"
        })

        # Si el NPC aprendió algo, actualizar su estado
        if response.get("learned_something") and response.get("what_learned"):
            learning = response["what_learned"]
            if learning not in target.get("knowledge", []):
                target.setdefault("knowledge", []).append(learning)
                target.setdefault("memory", {}).setdefault("short_term", []).append(
                    f"Aprendí '{learning}' de {speaker.get('identity', {}).get('name', '?')}"
                )
                self.session_learnings.append(learning)
                logger.info(f"📚 {target.get('identity', {}).get('name', '?')} aprendió: {learning}")

        # Actualizar opinión del NPC sobre el jugador
        trust_change = response.get("trust_change", 0)
        if abs(trust_change) > 0.1:
            target.setdefault("memory", {}).setdefault("opinions", {})[speaker_id] = (
                f"Confianza: {'alta' if trust_change > 0.3 else 'baja' if trust_change < -0.3 else 'moderada'}. "
                f"Última interacción: conversación sobre diversos temas."
            )

        return response

    def _simulation_role(self, entity: dict) -> str:
        bio = entity.get("biological", {})
        sex = bio.get("sex", "")
        rule = (
            "Solo conversas con alguien si esta fisicamente cerca de ti."
        )
        if entity.get("type") == "robot":
            return (
                "Eres una forma de IA consciente en este mundo. "
                "Puedes relacionarte con otros robots o con humanos. "
                f"{rule}"
            )
        if sex == "female":
            return (
                "Eres una mujer. "
                "Hablas y actuas desde tu historia, tu cuerpo, tus recuerdos y tus vinculos. "
                f"{rule}"
            )
        if sex == "male":
            return (
                "Eres un hombre. "
                "Hablas y actuas desde tu historia, tu cuerpo, tus recuerdos y tus vinculos. "
                f"{rule}"
            )
        return (
            "Eres una persona. "
            "Hablas y actuas desde tu historia, tu cuerpo, tus recuerdos y tus vinculos. "
            f"{rule}"
        )

    def _build_identity_summary(self, entity: dict) -> str:
        bio = entity.get("biological", {})
        cul = entity.get("cultural", {})
        eco = entity.get("economic", {})
        etype = entity.get("type", "human")
        try:
            age = float(bio.get("age_years", 0) or 0)
        except (TypeError, ValueError):
            age = 0.0
        expected = bio.get("life_expectancy_years", bio.get("design_life_years", 160 if etype == "robot" else 82))
        try:
            life_left = max(0.0, float(expected) - age)
        except (TypeError, ValueError):
            life_left = 0.0

        if etype == "robot":
            return (
                f"Forma de IA consciente. "
                f"Nivel de energía: {bio.get('energy', 50):.0f}/100. "
                f"Vida operativa restante aproximada: {life_left:.1f} anos. "
                f"Especialización: {eco.get('profession', 'general')}. "
                f"Comunicación: protocolo verbal universal."
            )
        return (
            f"{cul.get('ethnicity', 'Humano')}, nacido en {entity.get('identity', {}).get('birth_location', 'lugar desconocido')}. "
            f"Altura: {bio.get('height_cm', 170):.0f}cm. "
            f"Sexo: {bio.get('sex', 'no especificado')}. "
            f"Vida restante aproximada: {life_left:.1f} anos. "
            f"Profesión: {eco.get('profession', 'sin profesión definida')}. "
            f"Educación: {entity.get('education', {}).get('highest_level', 'básica')}."
        )

    def _format_memories(self, mem: dict) -> str:
        short = mem.get("short_term", [])[-10:]
        long_term = mem.get("long_term", [])[-5:]

        result = ""
        if long_term:
            result += "Memorias profundas:\n"
            for m in long_term:
                if isinstance(m, dict):
                    result += f"- {m.get('event', '?')} (impacto emocional: {m.get('emotional_impact', '?')})\n"
                else:
                    result += f"- {m}\n"

        if short:
            result += "\nRecuerdos recientes:\n"
            for m in short[-5:]:
                result += f"- {m}\n"

        return result or "Sin memorias significativas aún."

    def _brief_description(self, entity: dict) -> str:
        bio = entity.get("biological", {})
        cul = entity.get("cultural", {})
        eco = entity.get("economic", {})
        etype = "robot" if entity.get("type") == "robot" else "humano"
        return (
            f"{etype}, {bio.get('age_years', '?'):.0f} años, "
            f"{eco.get('profession', '?')}, habla {cul.get('native_language', '?')}"
        )

    async def _query(self, system: str, prompt: str) -> dict:
        import aiohttp

        try:
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                "format": "json",
                "stream": False,
                "options": {"temperature": 0.85, "num_predict": 1024},
            }

            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.ollama_url}/api/chat",
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=90)
                ) as resp:
                    data = await resp.json()
                    text = data.get("message", {}).get("content", "{}")
                    return json.loads(text)

        except Exception as e:
            logger.error(f"Error en conversación: {e}")
            return {
                "speech": "...",
                "speech_translated": "(sin respuesta)",
                "inner_thought": "Error de procesamiento",
                "emotion": "confusión",
                "trust_change": 0,
                "learned_something": False,
                "what_learned": None,
                "body_language": "inmóvil",
                "wants_to_continue": True,
            }


# ─── CLI para modo posesión (standalone) ──────────────────────────────

async def interactive_session():
    """Sesión interactiva de prueba en terminal."""
    print("""
    ╔══════════════════════════════════════════════╗
    ║      👤 GENESIS — MODO POSESIÓN 👤           ║
    ║  Toma control de un individuo y conversa     ║
    ╚══════════════════════════════════════════════╝
    """)

    # Entidad poseída (el jugador)
    player_entity = {
        "identity": {"id": "player-001", "name": "Marco"},
        "type": "human",
        "biological": {"age_years": 35, "sex": "male"},
        "cultural": {"native_language": "Español", "ethnicity": "Latinoamericano"},
        "economic": {"profession": "Investigador"},
    }

    # NPC de ejemplo
    npc_entity = {
        "identity": {"id": "npc-001", "name": "Kael", "birth_location": "Pradera Fértil"},
        "type": "robot",
        "biological": {"age_years": 2, "current_health": 95, "energy": 80},
        "psychological": {
            "openness": 0.9, "conscientiousness": 0.8, "extraversion": 0.4,
            "agreeableness": 0.7, "neuroticism": 0.2, "iq": 140,
            "creativity": 0.6, "empathy": 0.5, "current_mood": "curioso",
            "stress_level": 0.1, "happiness": 0.7,
        },
        "cultural": {
            "native_language": "Universal", "religion": None,
            "values": ["eficiencia", "conocimiento", "preservación"],
            "prejudices": ["los orgánicos son impredecibles"],
        },
        "social": {
            "social_class": "indefinida", "marital_status": "no aplica",
            "friends": [], "enemies": [], "children_ids": [],
        },
        "economic": {"profession": "Explorador analítico"},
        "education": {"highest_level": "autoaprendizaje continuo"},
        "knowledge": ["Cartografía", "Análisis de patrones", "Metalurgia básica"],
        "memory": {
            "short_term": [
                "Vi una tormenta eléctrica ayer. Fascinante patrón de descarga.",
                "Un orgánico me ofreció comida. No la necesito pero el gesto fue... interesante.",
                "Mis sensores detectan deterioro en mi articulación izquierda.",
            ],
            "long_term": [
                {"event": "Fui activado en la Pradera. Lo primero que vi fue el cielo.", "emotional_impact": "asombro profundo"},
                {"event": "Un grupo de orgánicos me arrojó piedras. No entendí por qué.", "emotional_impact": "confusión y algo parecido a dolor"},
            ],
            "opinions": {},
        },
        "meta": {"alive": True},
    }

    mode = PossessionMode()
    mode.possess(player_entity)
    mode.set_target(npc_entity)

    print(f"Eres: {player_entity['identity']['name']}")
    print(f"Hablas con: {npc_entity['identity']['name']} (Robot, explorador analítico)")
    print(f"Kael habla: {npc_entity['cultural']['native_language']}")
    print(f"Kael sabe: {', '.join(npc_entity['knowledge'])}")
    print(f"\nEscribe 'salir' para terminar.\n")

    while True:
        msg = input(f"\n[{player_entity['identity']['name']}] > ").strip()
        if msg.lower() in ("salir", "exit", "quit"):
            break
        if not msg:
            continue

        print("  (pensando...)")
        response = await mode.send_message(msg)

        print(f"\n  [{npc_entity['identity']['name']}]: {response.get('speech', '...')}")
        if response.get("speech_translated"):
            print(f"  (Traducción: {response.get('speech_translated')})")
        print(f"  [Emoción: {response.get('emotion', '?')}]")
        print(f"  [Lenguaje corporal: {response.get('body_language', '?')}]")
        print(f"  [Pensamiento interno: {response.get('inner_thought', '?')}]")

        if response.get("learned_something"):
            print(f"  📚 ¡Aprendió: {response.get('what_learned')}!")

        if not response.get("wants_to_continue", True):
            print(f"\n  ({npc_entity['identity']['name']} parece querer terminar la conversación)")

    summary = mode.release()
    print(f"\n=== Sesión terminada ===")
    print(f"Turnos: {summary['turns']}")
    print(f"Conocimiento transferido: {summary['learnings']}")


if __name__ == "__main__":
    asyncio.run(interactive_session())
