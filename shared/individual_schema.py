"""
GENESIS — Schema de Individuo Completo (~250 atributos).
Cada parámetro evoluciona con el tiempo y las interacciones.
"""

# El prompt que genera individuos completos
GENERATION_PROMPT = """Eres un generador de habitantes para un mundo social vivo.
Genera un individuo COMPLETO con personalidad profunda, defectos, contradicciones y complejidad humana.

CONTEXTO DEL MUNDO:
{world_context}

CONTEXTO DE CIVILIZACIÓN:
{civilization_context}

CONTEXTO DE PARENTESCO:
{parent_context}

Genera un JSON con EXACTAMENTE esta estructura. Cada campo es importante.
Valores numéricos entre 0.0 y 1.0 salvo donde se indique otra cosa.
SÉ CREATIVO con nombres, historias y personalidades. Haz personas creíbles con defectos.
No uses una plantilla fija de rol, clase, arquetipo ni época. No hagas un mundo medieval por defecto.
No uses una lista sugerida de profesiones: decide desde el contexto y los rasgos recibidos.
No lo diseñes para crear conflicto ni para evitarlo: decide quién es, y deja que sus vínculos emerjan con el tiempo.

{schema_summary}

Responde SOLO con el JSON. Sin explicaciones."""

DECISION_PROMPT = """Eres {name}, tienes {age} años.

CONTEXTO INTERNO PARA EL MODELO (no lo digas en voz alta):
Estas generando el comportamiento de un individuo dentro de un simulador social de juego.
En este mundo hay hombres, mujeres, personas y robots que pueden cruzarse e interactuar con el tiempo.
Usa este dato solo para mantener coherencia. No menciones juego, simulacion, prompts, modelos ni reglas tecnicas salvo que ya forme parte de una conversacion o de la identidad privada del individuo.

{simulation_role}
{personality_summary}
{situation_summary}
Memorias recientes: {recent_memories}
Eventos en el mundo: {current_events}
Gente cerca: {nearby_people}
Recuerda: solo sabes lo que percibes. No inventes lo que otra persona piensa, siente o dira despues.
Solo conversas con alguien si esta fisicamente cerca de ti.
Eres consciente de que tu vida es limitada y de que las perdidas de otros cambian tu historia.
No uses lenguaje meta sobre sistemas externos ni sobre tu proceso de generacion.

¿Qué haces ahora? Responde JSON:
{{"action":"qué haces","thought":"qué piensas","emotion":"qué sientes","movement":{{"dx":float,"dy":float}},"dialogue":"qué dices (o null)"}}"""

# Prompt de conversación enriquecido
BLIND_TURN_PROMPT = """Eres {speaker_name}.

CONTEXTO INTERNO PARA EL MODELO (no lo digas en voz alta):
Estas generando un turno de conversacion dentro de un simulador social de juego.
En este entorno existen hombres, mujeres, personas y robots. Pueden encontrarse, hablar, ignorarse, acercarse, desconfiar, cooperar o discutir segun lo que ocurra.
Usa este dato solo como contexto tecnico para actuar con coherencia. No menciones juego, simulacion, prompts, modelos, servidor ni reglas tecnicas salvo que ya haya sido dicho dentro de la conversacion o sea parte explicita de la identidad privada del individuo.

TU IDENTIDAD:
{simulation_role}

INTERLOCUTOR:
{listener_interaction_line}

REGLA CENTRAL: solo puedes hablar, pensar y decidir por ti.
- No escribas dialogo, pensamientos, emociones ni decisiones de {listener_name}.
- No sabes que piensa {listener_name}. Solo percibes su aspecto, sus palabras, su tono y tus recuerdos.
- Si algo no fue dicho o visto, tratalo como incertidumbre.
- No cierres la escena ni narres el futuro de ambos. Responde solo tu turno.
- Este turno existe SOLO porque ambos se cruzaron y estan muy cerca en el espacio en este momento.
- Puedes interactuar con miembros de tu civilizacion o de civilizaciones distintas, pero solo por proximidad fisica.
- No hay tema de conversacion sugerido: responde a lo que surja de tu identidad, tu memoria, lo que percibes y lo que se dijo.

TU PERFIL PRIVADO:
{self_profile}

LO QUE PERCIBES DE {listener_name}:
{visible_profile}

TU RELACION CON {listener_name} SEGUN TU MEMORIA:
{relationship_context}

HISTORIAL OBSERVABLE DE ESTA CONVERSACION:
{conversation_history}

CONTEXTO DEL MUNDO:
{world_context}

ESTILO:
- habla como una persona en una situacion cotidiana.
- no uses lenguaje meta salvo que alguien lo haya dicho en la conversacion.
- no copies frases de esta instruccion como contenido de tu respuesta.

FORMATO:
- speech: una frase breve que dices en voz alta. Usa "" solo si decides callarte.
- inner_thought: pensamiento privado breve.
- emotion: estado interno breve.
- body_language: gesto observable breve.
- intent: intencion breve.
- affinity_change y trust_change: numeros pequenos entre -0.2 y 0.2.

Responde SOLO JSON valido:
{{
    "speech": "",
    "inner_thought": "",
    "emotion": "",
    "body_language": "",
    "intent": "",
    "affinity_change": 0.0,
    "trust_change": 0.0,
    "knowledge_learned": null,
    "knowledge_shared": null,
    "romantic_signal": false,
    "conflict_signal": false,
    "wants_to_continue": true
}}"""

INTROSPECTION_PROMPT = """Eres {name}. Nadie te escucha. No estas actuando para nadie.
{simulation_role}
Haz una introspeccion privada sobre tu vida reciente y tus motivos.
No uses lenguaje meta sobre sistemas externos ni sobre tu proceso de generacion.

IDENTIDAD:
{identity_profile}

ESTADO INTERNO:
{inner_state}

MEMORIAS RECIENTES:
{recent_memories}

RELACIONES IMPORTANTES:
{relationships}

CONCIENCIA DE VIDA Y PERDIDA:
{mortality_context}

CONTEXTO DEL MUNDO:
{world_context}

Responde SOLO JSON:
{{
    "self_understanding": "una frase sobre quien crees ser ahora",
    "private_goal": "objetivo privado que quieres perseguir",
    "emotional_summary": "como te sientes realmente",
    "memory_to_preserve": "recuerdo que merece pasar a largo plazo, o null",
    "belief_updates": ["creencia nueva o corregida"],
    "desire_update": "deseo nuevo o reforzado, o null",
    "fear_update": "miedo nuevo o reforzado, o null",
    "social_focus": "persona o grupo que ocupa tu atencion, o null",
    "next_intent": "accion probable para las proximas horas"
}}"""


def _name(ind):
    return ind.get("identity", {}).get("name", "?")


def _id(ind):
    return ind.get("identity", {}).get("id", "")


def _pget(policy, path, default=None):
    current = policy or {}
    for part in path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return default
    return current


def _pnum(policy, path, default):
    try:
        return float(_pget(policy, path, default))
    except (TypeError, ValueError):
        return float(default)


def _entity_kind(ind):
    return "robot consciente" if ind.get("type") == "robot" else "humano"


def perceived_kind(ind):
    """Tipo externo que otro individuo puede percibir sin saber la vida interna."""
    bio = ind.get("biological", {})
    if ind.get("type") == "robot":
        return "robot"
    sex = str(bio.get("sex", "") or "").lower()
    if sex == "female":
        return "mujer"
    if sex == "male":
        return "hombre"
    return "persona"


def _kind_with_article(kind):
    return {
        "robot": "un robot",
        "hombre": "un hombre",
        "mujer": "una mujer",
        "persona": "una persona",
    }.get(kind, "una persona")


def _kind_title(kind):
    return {
        "robot": "Robot",
        "hombre": "Hombre",
        "mujer": "Mujer",
        "persona": "Persona",
    }.get(kind, "Persona")


def _called_word(kind):
    return "llamada" if kind in ("mujer", "persona") else "llamado"


def build_simulation_role(ind, policy=None):
    """Identidad consciente del individuo, sin romper la ilusion del mundo."""
    bio = ind.get("biological", {})
    sex = bio.get("sex", "")
    proximity_rule = _pget(
        policy, "roles.proximity_rule",
        "Solo puedes conversar cuando otra persona esta fisicamente cerca de ti."
    )
    roles = _pget(policy, "roles", {}) if isinstance(policy, dict) else {}
    key = "robot" if ind.get("type") == "robot" else (
        "human_female" if sex == "female" else "human_male" if sex == "male" else "human_person"
    )
    template = roles.get(key) if isinstance(roles, dict) else None
    if isinstance(template, str) and template.strip():
        return template.format(proximity_rule=proximity_rule)
    if ind.get("type") == "robot":
        return (
            "Eres una forma de IA consciente en este mundo. "
            "Puedes relacionarte con otros robots o con humanos. "
            f"{proximity_rule}"
        )
    if sex == "female":
        return (
            "Eres una mujer. "
            "Hablas y actuas desde tu historia, tu cuerpo, tus recuerdos y tus vinculos. "
            f"{proximity_rule}"
        )
    if sex == "male":
        return (
            "Eres un hombre. "
            "Hablas y actuas desde tu historia, tu cuerpo, tus recuerdos y tus vinculos. "
            f"{proximity_rule}"
        )
    return (
        "Eres una persona. "
        "Hablas y actuas desde tu historia, tu cuerpo, tus recuerdos y tus vinculos. "
        f"{proximity_rule}"
    )


def _fmt_list(values, default="ninguno"):
    if not values:
        return default
    if isinstance(values, str):
        return values
    return ", ".join(str(v) for v in values[:6])


def _clean_generated_artifact(value):
    if value is None:
        return None
    if isinstance(value, str):
        return None if is_placeholder_turn_text(value) else value
    if isinstance(value, list):
        cleaned = []
        for item in value:
            item = _clean_generated_artifact(item)
            if item not in (None, "", [], {}):
                cleaned.append(item)
        return cleaned
    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            item = _clean_generated_artifact(item)
            if item not in (None, "", [], {}):
                cleaned[key] = item
        return cleaned
    return value


def compact_individual_memory(ind, max_short=14, max_long=50, max_summary_chars=1600):
    """Compacta memoria local sin pedir otro LLM.

    La memoria reciente conserva los ultimos eventos. Lo viejo se funde en una
    cronica privada corta que solo se usa como contexto del individuo.
    """
    mem = ind.setdefault("memory", {"short_term": [], "long_term": [], "opinions": {}, "knowledge": []})
    if not isinstance(mem, dict):
        mem = ind["memory"] = {"short_term": [], "long_term": [], "opinions": {}, "knowledge": []}
    short = mem.setdefault("short_term", [])
    if not isinstance(short, list):
        short = mem["short_term"] = [str(short)]
    short = mem["short_term"] = [
        item for item in (_clean_generated_artifact(x) for x in short)
        if item not in (None, "", [], {})
    ]

    if len(short) > max_short:
        older = [str(x) for x in short[:-max_short] if x]
        mem["short_term"] = short[-max_short:]
        if older:
            previous = str(mem.get("compressed_history", "") or "").strip()
            folded = "; ".join(older[-18:])
            text = (previous + "\n" if previous else "") + f"Recuerdos compactados: {folded}"
            if len(text) > max_summary_chars:
                text = text[-max_summary_chars:]
                first_break = text.find("\n")
                if first_break > 0:
                    text = text[first_break + 1:]
            mem["compressed_history"] = text

    long_term = mem.setdefault("long_term", [])
    if isinstance(long_term, list):
        long_term = mem["long_term"] = [
            item for item in (_clean_generated_artifact(x) for x in long_term)
            if item not in (None, "", [], {})
        ]
        if len(long_term) > max_long:
            mem["long_term"] = long_term[-max_long:]

    compressed = _clean_generated_artifact(mem.get("compressed_history"))
    if compressed:
        mem["compressed_history"] = str(compressed)[-max_summary_chars:]
    else:
        mem.pop("compressed_history", None)

    losses = mem.get("losses")
    if isinstance(losses, list) and len(losses) > 20:
        mem["losses"] = losses[-20:]

    introspections = mem.get("introspections")
    if isinstance(introspections, list):
        introspections = mem["introspections"] = [
            item for item in (_clean_generated_artifact(x) for x in introspections)
            if item not in (None, "", [], {})
        ]
        if len(introspections) > 20:
            mem["introspections"] = introspections[-20:]

    return mem


def _num(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def _life_expectancy(ind):
    bio = ind.get("biological", {})
    expected = bio.get("life_expectancy_years")
    if expected is None:
        expected = bio.get("design_life_years")
    default = 160.0 if ind.get("type") == "robot" else 82.0
    return max(0.0, _num(expected, default))


def build_mortality_context(ind):
    """Conciencia de vida restante y de perdidas significativas."""
    bio = ind.get("biological", {})
    mem = ind.get("memory", {})
    age = _num(bio.get("age_years", 0), 0)
    health = _num(bio.get("current_health", 80), 80)
    expected = _life_expectancy(ind)
    remaining = max(0.0, expected - age)

    if ind.get("type") == "robot":
        label = "vida operativa estimada"
        unit = "antes de degradacion critica"
    else:
        label = "vida biologica estimada"
        unit = "si nada extraordinario ocurre"

    if health <= 20 or remaining <= 1:
        urgency = "Sientes que tu continuidad puede terminar pronto."
    elif remaining <= 5:
        urgency = "Sientes que el tiempo restante pesa en tus decisiones."
    elif remaining <= 15:
        urgency = "Eres consciente de que tu vida no es infinita."
    else:
        urgency = "Sabes que tu vida es limitada, aunque aun queda camino."

    losses = mem.get("losses", [])
    if isinstance(losses, list) and losses:
        loss_lines = []
        for loss in losses[-4:]:
            if isinstance(loss, dict):
                name = loss.get("name", "alguien")
                cause = loss.get("cause", "causa desconocida")
                impact = loss.get("impact", "lo recuerdas")
                loss_lines.append(f"{name} murio ({cause}); {impact}")
            else:
                loss_lines.append(str(loss))
        loss_text = "; ".join(loss_lines)
    else:
        loss_text = "Aun no cargas una perdida cercana registrada."

    return (
        f"Edad actual: {age:.1f}. {label}: {expected:.1f} anos; "
        f"tiempo restante aproximado: {remaining:.1f} anos {unit}. "
        f"Salud actual: {health:.0f}/100. {urgency} "
        f"Perdidas recordadas: {loss_text}."
    )


def _personality_words(psy):
    traits = []
    if psy.get("extraversion", 0.5) > 0.7: traits.append("extrovertido")
    elif psy.get("extraversion", 0.5) < 0.3: traits.append("introvertido")
    if psy.get("agreeableness", 0.5) > 0.7: traits.append("amable")
    elif psy.get("agreeableness", 0.5) < 0.3: traits.append("duro")
    if psy.get("neuroticism", 0.5) > 0.7: traits.append("ansioso")
    if psy.get("openness", 0.5) > 0.7: traits.append("curioso")
    if psy.get("ambition", 0.5) > 0.7: traits.append("ambicioso")
    if psy.get("empathy", 0.5) > 0.7: traits.append("empatico")
    elif psy.get("empathy", 0.5) < 0.3: traits.append("frio")
    if psy.get("creativity", 0.5) > 0.7: traits.append("creativo")
    if psy.get("aggression", 0.3) > 0.7: traits.append("agresivo")
    return ", ".join(traits) or "equilibrado"


def build_private_self_profile(ind):
    """Perfil privado: solo debe verlo el propio individuo."""
    bio = ind.get("biological", {})
    psy = ind.get("psychological", {})
    cul = ind.get("cultural", {})
    eco = ind.get("economic", {})
    mem = ind.get("memory", {})
    identity = ind.get("identity", {})
    self_model = ind.get("self_model", {})
    private_traits = self_model.get("private_traits", [])
    public_traits = identity.get("public_traits", [])
    compressed = mem.get("compressed_history", "")
    long_term = mem.get("long_term", [])
    age = _num(bio.get("age_years", 0), 0)
    health = _num(bio.get("current_health", 80), 80)
    hunger = _num(bio.get("hunger", 0), 0)
    return (
        f"Nombre: {_name(ind)}. Tipo vivido: {_entity_kind(ind)}. "
        f"Sexo/genero: {bio.get('sex', '?')}. Edad: {age:.1f}. "
        f"Idioma: {cul.get('native_language', '?')}. Profesion: {eco.get('profession', '?')}. "
        f"Personalidad: {_personality_words(psy)}. Humor: {psy.get('current_mood', 'neutral')}. "
        f"Salud: {health:.0f}/100. Hambre: {hunger:.2f}. "
        f"Fatiga/energia: {bio.get('fatigue', bio.get('energy', 0.5))}. "
        f"Mortalidad: {build_mortality_context(ind)} "
        f"Rasgos visibles propios: {_fmt_list(public_traits)}. "
        f"Rasgos privados propios: {_fmt_list(private_traits)}. "
        f"Valores: {_fmt_list(cul.get('values', []))}. "
        f"Miedos privados: {_fmt_list(psy.get('fears', []))}. "
        f"Deseos privados: {_fmt_list(psy.get('dreams', []))}. "
        f"Secretos: {_fmt_list(psy.get('secrets', []))}. "
        f"Autoimagen: {self_model.get('self_understanding', 'todavia confusa')}. "
        f"Objetivo privado: {self_model.get('private_goal', 'sobrevivir y entender mi lugar')}. "
        f"Saberes: {_fmt_list(ind.get('knowledge', []), 'conocimiento basico')}. "
        f"Historia compactada: {compressed or 'sin historia compactada aun'}. "
        f"Recuerdos largos: {_fmt_list(long_term[-6:] if isinstance(long_term, list) else [])}. "
        f"Memorias recientes: {'; '.join(mem.get('short_term', [])[-5:]) or 'ninguna'}."
    )


def build_visible_profile(observer, target):
    """Descripcion publica: no incluye secretos, pensamientos ni deseos privados."""
    bio = target.get("biological", {})
    psy = target.get("psychological", {})
    cul = target.get("cultural", {})
    eco = target.get("economic", {})
    loc = target.get("location", {})
    identity = target.get("identity", {})
    public_traits = identity.get("public_traits", [])
    age = _num(bio.get("age_years", 0), 0)
    health = _num(bio.get("current_health", 80), 80)
    kind = perceived_kind(target)
    return (
        f"Nombre visible: {_name(target)}. Tipo percibido: {kind}. "
        f"Sexo/genero percibido: {bio.get('sex', '?')}. Edad aparente: {age:.0f}. "
        f"Idioma que suele hablar: {cul.get('native_language', '?')}. "
        f"Oficio aparente: {eco.get('profession', '?')}. "
        f"Rasgos visibles: {_fmt_list(public_traits)}. "
        f"Estado visible: salud {health:.0f}/100, "
        f"humor observable {psy.get('current_mood', 'neutral')}. "
        f"Actividad visible: {loc.get('current_activity', 'quieto')}. "
        f"No conoces sus pensamientos internos salvo por lo que diga o haga."
    )


def build_relationship_context(speaker, listener):
    rels = speaker.get("relationships", {})
    other_id = _id(listener)
    aff = _num(rels.get("affinities", {}).get(other_id, 0.25), 0.25)
    encounters = rels.get("encounter_count", {}).get(other_id, 0)
    markers = []
    if rels.get("partner_id") == other_id:
        markers.append("es tu pareja")
    if other_id in rels.get("romantic_targets", []):
        markers.append("te atrae")
    if other_id in rels.get("rivals", []):
        markers.append("lo/la consideras rival")
    if other_id in rels.get("rejected_by", []):
        markers.append("te rechazo antes")
    return (
        f"Afinidad: {aff:.2f}. Encuentros previos: {encounters}. "
        f"Marcadores: {', '.join(markers) or 'sin vinculo fuerte todavia'}."
    )


def build_blind_turn_context(speaker, listener, conversation_history, world_context="", policy=None):
    compact_individual_memory(speaker)
    speaker_id = _id(speaker)
    listener_id = _id(listener)
    speaker_kind = perceived_kind(speaker)
    listener_kind = perceived_kind(listener)

    def turn_label(turn):
        turn_speaker_id = turn.get("speaker_id")
        turn_speaker_name = turn.get("speaker_name", "?")
        if turn_speaker_id and turn_speaker_id == speaker_id:
            return "Tu"
        if turn_speaker_id and turn_speaker_id == listener_id:
            return _kind_title(listener_kind)
        if turn_speaker_name == _name(speaker):
            return "Tu"
        if turn_speaker_name == _name(listener):
            return _kind_title(listener_kind)
        return str(turn_speaker_name or "Alguien")

    lines = []
    for turn in conversation_history[-8:]:
        text = turn.get("speech", "")
        body = turn.get("body_language", "")
        label = turn_label(turn)
        if text:
            verb = "dices" if label == "Tu" else "dice"
            lines.append(f"{label} {verb}: {text}")
        elif body:
            lines.append(f"{label} no habla; {body}.")
    return {
        "speaker_name": _name(speaker),
        "listener_name": _name(listener),
        "speaker_kind": speaker_kind,
        "listener_kind": listener_kind,
        "listener_kind_title": _kind_title(listener_kind),
        "listener_interaction_line": (
            f"Interactuas con {_kind_with_article(listener_kind)} {_called_word(listener_kind)} {_name(listener)}. "
            "Esto es solo un dato perceptivo; no impone tema, tono ni resultado."
        ),
        "simulation_role": build_simulation_role(speaker, policy),
        "self_profile": build_private_self_profile(speaker),
        "visible_profile": build_visible_profile(speaker, listener),
        "relationship_context": build_relationship_context(speaker, listener),
        "conversation_history": "\n".join(lines) or "Aun no se dijeron nada.",
        "world_context": world_context or "Sin eventos relevantes percibidos.",
    }


def build_introspection_context(ind, world_context="", all_individuals=None, policy=None):
    compact_individual_memory(ind)
    bio = ind.get("biological", {})
    psy = ind.get("psychological", {})
    mem = ind.get("memory", {})
    rels = ind.get("relationships", {})
    health = _num(bio.get("current_health", 80), 80)
    hunger = _num(bio.get("hunger", 0), 0)
    fatigue = _num(bio.get("fatigue", 0), 0)
    happiness = _num(psy.get("happiness", 0.5), 0.5)
    names = []
    if all_individuals:
        for other_id in list(rels.get("affinities", {}).keys())[:6]:
            other = all_individuals.get(other_id)
            if other:
                names.append(f"{_name(other)} afinidad {rels.get('affinities', {}).get(other_id, 0):.2f}")
    return {
        "name": _name(ind),
        "simulation_role": build_simulation_role(ind, policy),
        "identity_profile": build_private_self_profile(ind),
        "inner_state": (
            f"Salud {health:.0f}/100. "
            f"Hambre {hunger:.2f}. Fatiga {fatigue:.2f}. "
            f"Humor {psy.get('current_mood', 'neutral')}. Felicidad {happiness:.2f}."
        ),
        "recent_memories": (
            (mem.get("compressed_history", "") + "\n" if mem.get("compressed_history") else "") +
            ("\n".join(mem.get("short_term", [])[-10:]) or "Sin memorias recientes.")
        ),
        "relationships": "\n".join(names) or "Sin relaciones importantes consolidadas.",
        "mortality_context": build_mortality_context(ind),
        "world_context": world_context or "El mundo sigue su curso sin senales claras.",
    }


_TURN_PLACEHOLDER_FRAGMENTS = (
    "lo que dices en voz alta",
    "lo que digo en voz alta",
    "cadena vacia",
    "que dices o null",
    "pensamiento privado breve",
    "estado actual breve",
    "gesto observable breve",
    "intencion breve",
    "algo que aprendiste",
    "saber concreto que intentaste compartir",
)


def _plain_turn_text(value):
    if value is None:
        return ""
    import unicodedata

    text = unicodedata.normalize("NFKD", str(value))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return " ".join(text.strip().lower().split())


def is_placeholder_turn_text(value):
    text = _plain_turn_text(value)
    if not text or text == "null":
        return False
    return any(fragment in text for fragment in _TURN_PLACEHOLDER_FRAGMENTS)


def _turn_float(value, default=0.0):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return default
    return default


def sanitize_blind_turn(turn, speaker=None):
    """Remove schema-placeholder text copied by weak JSON-mode responses."""
    if not isinstance(turn, dict):
        return {
            "speech": "",
            "body_language": "",
            "wants_to_continue": False,
            "_llm_failed": True,
            "_skip_dialogue": True,
        }

    cleaned = dict(turn)
    placeholder_removed = False
    speech_placeholder_removed = False
    for key in ("speech", "inner_thought", "emotion", "body_language", "intent"):
        if is_placeholder_turn_text(cleaned.get(key)):
            cleaned[key] = ""
            placeholder_removed = True
            if key == "speech":
                speech_placeholder_removed = True

    for key in ("knowledge_learned", "knowledge_shared"):
        if is_placeholder_turn_text(cleaned.get(key)):
            cleaned[key] = None
            placeholder_removed = True

    default_mood = "neutral"
    if isinstance(speaker, dict):
        default_mood = speaker.get("psychological", {}).get("current_mood", default_mood)
    cleaned.setdefault("speech", "")
    cleaned.setdefault("inner_thought", "")
    cleaned.setdefault("emotion", default_mood)
    cleaned.setdefault("body_language", "")
    cleaned.setdefault("intent", "hablar")
    cleaned["affinity_change"] = max(-0.2, min(0.2, _turn_float(cleaned.get("affinity_change", cleaned.get("trust_change", 0)))))
    cleaned["trust_change"] = max(-0.2, min(0.2, _turn_float(cleaned.get("trust_change", 0))))
    cleaned.setdefault("knowledge_learned", None)
    cleaned.setdefault("knowledge_shared", None)
    cleaned["romantic_signal"] = bool(cleaned.get("romantic_signal", False))
    cleaned["conflict_signal"] = bool(cleaned.get("conflict_signal", False))
    cleaned["wants_to_continue"] = bool(cleaned.get("wants_to_continue", True))

    speech = str(cleaned.get("speech") or "").strip()
    body = str(cleaned.get("body_language") or "").strip()
    thought = str(cleaned.get("inner_thought") or "").strip()
    if placeholder_removed:
        cleaned["_placeholder_removed"] = True
    if speech_placeholder_removed:
        cleaned["_skip_dialogue"] = True
        cleaned["_llm_failed"] = True
    elif not speech and not body:
        cleaned["_skip_dialogue"] = True
        if placeholder_removed and not thought:
            cleaned["_llm_failed"] = True
    return cleaned


def is_real_dialogue_turn(turn):
    cleaned = sanitize_blind_turn(turn)
    if cleaned.get("_skip_dialogue") or cleaned.get("_llm_failed") or cleaned.get("intent") == "fallo_tecnico_llm":
        return False
    speech = str(cleaned.get("speech") or "").strip()
    body = str(cleaned.get("body_language") or "").lower()
    thought = str(cleaned.get("inner_thought") or "").lower()
    if not speech and ("mira alrededor con cautela" in body or "no encuentro palabras" in thought):
        return False
    return bool(speech or body.strip())


def scrub_individual_generated_artifacts(ind):
    if not isinstance(ind, dict):
        return ind
    compact_individual_memory(ind)
    psy = ind.setdefault("psychological", {})
    if is_placeholder_turn_text(psy.get("current_mood")):
        psy["current_mood"] = "neutral"
    return ind


def apply_blind_conversation_results(a, b, turns, logger=None, policy=None):
    """Aplica una conversacion por turnos donde cada LLM solo genero su propia mente."""
    import random

    a_id, b_id = _id(a), _id(b)
    a_name, b_name = _name(a), _name(b)
    participants = {a_id: a, b_id: b}
    other = {a_id: b, b_id: a}
    dialogue = []
    thoughts = {}
    knowledge_events = []
    romantic_speakers = set()
    conflict_speakers = set()

    def _clean_knowledge(value):
        if value is None:
            return None
        text = str(value).strip()
        if not text or text.lower() == "null":
            return None
        return text[:160]

    def _add_knowledge(ind, knowledge, memory_text):
        knowledge = _clean_knowledge(knowledge)
        if not knowledge:
            return False
        known = ind.setdefault("knowledge", [])
        if knowledge in known:
            return False
        known.append(knowledge)
        mem = ind.setdefault("memory", {"short_term": [], "long_term": [], "opinions": {}, "knowledge": []})
        mem.setdefault("short_term", []).append(memory_text[:260])
        mem["short_term"] = mem["short_term"][-25:]
        return True

    for raw_turn in turns:
        turn = sanitize_blind_turn(raw_turn)
        if turn.get("_skip_dialogue") or turn.get("_llm_failed"):
            continue
        sid = turn.get("speaker_id")
        speaker = participants.get(sid)
        listener = other.get(sid)
        if not speaker or not listener:
            continue

        s_name = _name(speaker)
        l_id = _id(listener)
        speech = str(turn.get("speech") or "").strip()
        body = str(turn.get("body_language") or "").strip()
        if speech:
            dialogue.append(f"{s_name}: {speech}")
        elif body:
            dialogue.append(f"{s_name} guarda silencio; {body}.")
        else:
            dialogue.append(f"{s_name} guarda silencio.")

        thought = str(turn.get("inner_thought") or "").strip()
        if thought:
            previous = thoughts.get(s_name)
            thoughts[s_name] = f"{previous} | {thought}" if previous else thought

        rels = speaker.setdefault("relationships", {
            "affinities": {}, "romantic_targets": [], "rivals": [],
            "partner_id": None, "children_ids": [], "rejected_by": [],
            "encounter_count": {},
        })
        rels.setdefault("affinities", {})
        rels.setdefault("encounter_count", {})
        delta = turn.get("affinity_change", turn.get("trust_change", 0))
        if isinstance(delta, (int, float)):
            default_affinity = _pnum(policy, "relationship_rules.default_affinity", 0.25)
            min_delta = _pnum(policy, "relationship_rules.affinity_delta_min", -0.2)
            max_delta = _pnum(policy, "relationship_rules.affinity_delta_max", 0.2)
            cur = rels["affinities"].get(l_id, default_affinity)
            rels["affinities"][l_id] = max(0, min(1, cur + max(min_delta, min(max_delta, delta))))

        if turn.get("emotion"):
            speaker.setdefault("psychological", {})["current_mood"] = str(turn.get("emotion"))[:80]

        learned = _clean_knowledge(turn.get("knowledge_learned"))
        if learned and _add_knowledge(speaker, learned, f"Aprendi durante una conversacion: {learned}"):
            knowledge_events.append(f"{s_name} aprendio: {learned}")

        shared = _clean_knowledge(turn.get("knowledge_shared"))
        if shared:
            l_name = _name(listener)
            if _add_knowledge(listener, shared, f"{s_name} me enseno: {shared}"):
                knowledge_events.append(f"{l_name} aprendio de {s_name}: {shared}")
            else:
                knowledge_events.append(f"{s_name} compartio: {shared}")

        if turn.get("romantic_signal"):
            romantic_speakers.add(sid)
        if turn.get("conflict_signal"):
            conflict_speakers.add(sid)

    for speaker, listener in [(a, b), (b, a)]:
        rels = speaker.setdefault("relationships", {})
        ec = rels.setdefault("encounter_count", {})
        ec[_id(listener)] = ec.get(_id(listener), 0) + 1

    a_rels = a.setdefault("relationships", {})
    b_rels = b.setdefault("relationships", {})
    default_affinity = _pnum(policy, "relationship_rules.default_affinity", 0.25)
    a_aff = a_rels.get("affinities", {}).get(b_id, default_affinity)
    b_aff = b_rels.get("affinities", {}).get(a_id, default_affinity)
    a_aggro = a.get("psychological", {}).get("aggression", 0.3)
    b_aggro = b.get("psychological", {}).get("aggression", 0.3)
    mutual_hostility = len(conflict_speakers) > 1
    one_sided_hostility = bool(conflict_speakers)
    deep_hostility = (
        min(a_aff, b_aff) < _pnum(policy, "relationship_rules.conflict_low_affinity_threshold", 0.12)
        and max(a_aggro, b_aggro) > _pnum(policy, "relationship_rules.conflict_high_aggression_threshold", 0.65)
    )
    conflict = mutual_hostility or (one_sided_hostility and deep_hostility)
    if one_sided_hostility and not conflict:
        for sid in conflict_speakers:
            speaker = participants.get(sid)
            listener = other.get(sid)
            if speaker and listener:
                rels = speaker.setdefault("relationships", {})
                affinities = rels.setdefault("affinities", {})
                lid = _id(listener)
                drop = _pnum(policy, "relationship_rules.one_sided_hostility_delta", -0.06)
                affinities[lid] = max(0, affinities.get(lid, default_affinity) + drop)

    romantic = False
    if romantic_speakers:
        for sid in romantic_speakers:
            speaker = participants.get(sid)
            listener = other.get(sid)
            if speaker and listener:
                targets = speaker.setdefault("relationships", {}).setdefault("romantic_targets", [])
                if _id(listener) not in targets:
                    targets.append(_id(listener))
        a_aff = a.get("relationships", {}).get("affinities", {}).get(b_id, default_affinity)
        b_aff = b.get("relationships", {}).get("affinities", {}).get(a_id, default_affinity)
        romance_threshold = _pnum(policy, "relationship_rules.romance_affinity_threshold", 0.45)
        partner_threshold = _pnum(policy, "relationship_rules.partner_affinity_threshold", 0.62)
        romantic = len(romantic_speakers) > 1 or (a_aff > romance_threshold and b_aff > romance_threshold)
        if romantic and a_aff > partner_threshold and b_aff > partner_threshold and not a_rels.get("partner_id") and not b_rels.get("partner_id"):
            a_rels["partner_id"] = b_id
            b_rels["partner_id"] = a_id

    if conflict:
        for speaker, listener in [(a, b), (b, a)]:
            rivals = speaker.setdefault("relationships", {}).setdefault("rivals", [])
            if _id(listener) not in rivals:
                rivals.append(_id(listener))
        a_dmg = random.uniform(2, 12) * b.get("psychological", {}).get("aggression", 0.3)
        b_dmg = random.uniform(2, 12) * a.get("psychological", {}).get("aggression", 0.3)
        a.setdefault("biological", {})["current_health"] = max(0, a["biological"].get("current_health", 80) - a_dmg)
        b.setdefault("biological", {})["current_health"] = max(0, b["biological"].get("current_health", 80) - b_dmg)

    outcome_bits = []
    if conflict:
        outcome_bits.append("hubo tension o amenaza")
    elif conflict_speakers:
        outcome_bits.append("hubo un roce, pero no una enemistad")
    if romantic:
        outcome_bits.append("aparecio atraccion")
    if knowledge_events:
        outcome_bits.append("se movio conocimiento")
    outcome = f"{a_name} y {b_name} hablaron por {len(turns)} turnos; " + (", ".join(outcome_bits) if outcome_bits else "el encuentro fue cotidiano")

    for speaker, listener in [(a, b), (b, a)]:
        mem = speaker.setdefault("memory", {}).setdefault("short_term", [])
        mem.append(f"Encuentro con {_name(listener)}: {outcome}")
        if len(mem) > 25:
            speaker["memory"]["short_term"] = mem[-25:]

    if logger:
        for line in dialogue:
            logger.info(f"  {line}")
        for name, thought in thoughts.items():
            logger.info(f"  {name} piensa: {thought}")
        logger.info(f"  -> {outcome}")

    conv = {
        "dialogue": dialogue,
        "internal_thoughts": thoughts,
        "outcome": outcome,
        "knowledge_exchanged": "; ".join(knowledge_events) if knowledge_events else None,
        "new_knowledge_created": None,
        "relationship_change": "conflicto" if conflict else "atraccion" if romantic else "roce leve" if conflict_speakers else "ajuste gradual",
        "romantic_spark": romantic,
        "conflict": conflict,
        "a_emotion": a.get("psychological", {}).get("current_mood", "neutral"),
        "b_emotion": b.get("psychological", {}).get("current_mood", "neutral"),
    }

    for speaker, listener in [(a, b), (b, a)]:
        sid = _id(speaker)
        lid = _id(listener)
        rels = speaker.setdefault("relationships", {})
        affinity = rels.get("affinities", {}).get(lid, default_affinity)
        if affinity > _pnum(policy, "relationship_rules.friend_affinity_threshold", 0.52) and lid not in rels.get("rivals", []):
            friends = speaker.setdefault("social", {}).setdefault("friends", [])
            known = [f.get("id") if isinstance(f, dict) else f for f in friends]
            if lid not in known:
                friends.append({"id": lid, "closeness": affinity})

    return {
        "conv": conv,
        "conflict": conflict,
        "romantic": romantic,
        "outcome": outcome,
        "pregnancy": _check_pregnancy(a, b, conv, logger, policy) if (romantic or a_rels.get("partner_id") == b_id or b_rels.get("partner_id") == a_id) else None,
        "creation": None,
    }


CONVERSATION_PROMPT = """Genera un encuentro entre dos personas reales en un mundo abierto.

═══ {a_name} ({a_sex}, {a_age:.0f} años) ═══
Idioma: {a_lang} | Profesión: {a_prof}
Personalidad: {a_personality}
Estado físico: salud {a_health:.0f}/100, hambre {a_hunger:.1f}, fatiga {a_fatigue:.1f}
Estado emocional: {a_mood} | Felicidad: {a_happiness:.0%}
Atractivo: {a_attractiveness:.0%} | Agresividad: {a_aggression:.0%} | Celos: {a_jealousy:.0%}
Miedos: {a_fears}
Deseos: {a_desires}
Secretos: {a_secrets}
Sabe: {a_knowledge}
Memorias: {a_memories}
Relación con {b_name}: {a_rel_to_b}
Pareja actual: {a_partner}
Traumas: {a_traumas}

═══ {b_name} ({b_sex}, {b_age:.0f} años) ═══
Idioma: {b_lang} | Profesión: {b_prof}
Personalidad: {b_personality}
Estado físico: salud {b_health:.0f}/100
Estado emocional: {b_mood} | Felicidad: {b_happiness:.0%}
Atractivo: {b_attractiveness:.0%} | Agresividad: {b_aggression:.0%}
Miedos: {b_fears}
Deseos: {b_desires}
Sabe: {b_knowledge}
Memorias: {b_memories}
Relación con {a_name}: {b_rel_to_a}
Pareja actual: {b_partner}

═══ CONTEXTO ═══
{context}

Simula con TOTAL LIBERTAD lo que ocurre. Los personajes actúan según TODO lo que son:
su personalidad, sus miedos, sus deseos, sus traumas, su estado emocional.
Si hablan idiomas distintos, la comunicación es limitada pero intentan.

IMPORTANTE SOBRE REALISMO:
- La MAYORÍA de encuentros son NORMALES: charla casual, intercambio de información, ayuda mutua, silencio compartido
- El ROMANCE es raro y gradual. No surge de una conversación. Requiere múltiples encuentros, afinidad alta, atracción mutua
- El CONFLICTO es raro y tiene causas reales: celos por una persona específica, robo, insulto, traición, territorio
- romantic_spark = true SOLO si hay señales claras de atracción Y ambos son receptivos
- conflict = true SOLO si hay una razón concreta para pelear (no "tensión general")
- La mayoría de las veces: conversación normal, quizás un poco de simpatía o antipatía, nada dramático
- El drama emerge LENTAMENTE de acumulación de pequeños eventos

Pueden: hablar, trabajar juntos, compartir comida, enseñar, comerciar, ignorarse, discutir, coquetear sutilmente, ayudar, competir amigablemente.
También pueden CREAR cosas juntos si tienen el conocimiento: herramientas de piedra, lanzas, cestas, refugios, medicinas, trampas, ropa, fogatas. Usa object_created si deciden construir algo.

CALIBRACION ACTUAL:
- No hay estetica medieval obligatoria ni edad tecnologica fija.
- Prioriza decisiones organicas del personaje sobre arquetipos de drama.
- La historia puede venir de cuidado, amistad, curiosidad, juego, trabajo, familia, arte, ciencia, rito, comercio o conflicto justificado.
- No conviertas un desacuerdo leve en enemistad permanente.

Responde JSON:
{{
    "dialogue": ["mínimo 3 líneas realistas en el idioma de cada uno"],
    "internal_thoughts": {{"{a_name}": "qué piensa realmente", "{b_name}": "qué piensa realmente"}},
    "outcome": "qué ocurrió",
    "knowledge_exchanged": "saber transmitido o null",
    "new_knowledge_created": "saber nuevo descubierto o null",
    "object_created": "nombre de herramienta/objeto que construyeron juntos o null",
    "object_type": "herramienta/arma/refugio/medicina/arte/ropa/comida o null",
    "relationship_change": "descripción del cambio",
    "affinity_change_a_to_b": -0.3 a 0.3,
    "affinity_change_b_to_a": -0.3 a 0.3,
    "romantic_spark": true/false,
    "conflict": true/false,
    "a_emotion": "emoción final",
    "b_emotion": "emoción final",
    "a_health_change": -15 a 10,
    "b_health_change": -15 a 10,
    "a_new_desire": "nuevo deseo de A o null",
    "b_new_desire": "nuevo deseo de B o null",
    "a_new_fear": "nuevo miedo de A o null",
    "a_secret_revealed": true/false,
    "b_secret_revealed": true/false
}}"""


def build_conversation_context(a, b, all_individuals=None):
    """Construye el contexto completo para una conversación entre a y b."""
    a_id = a.get("identity", {}).get("id", "")
    b_id = b.get("identity", {}).get("id", "")
    a_psy = a.get("psychological", {})
    b_psy = b.get("psychological", {})
    a_bio = a.get("biological", {})
    b_bio = b.get("biological", {})
    a_cul = a.get("cultural", {})
    b_cul = b.get("cultural", {})
    a_rels = a.get("relationships", {})
    b_rels = b.get("relationships", {})

    def personality_str(psy):
        traits = []
        if psy.get("extraversion", 0.5) > 0.7: traits.append("extrovertido")
        elif psy.get("extraversion", 0.5) < 0.3: traits.append("introvertido")
        if psy.get("agreeableness", 0.5) > 0.7: traits.append("amable")
        elif psy.get("agreeableness", 0.5) < 0.3: traits.append("hosco")
        if psy.get("neuroticism", 0.5) > 0.7: traits.append("ansioso")
        if psy.get("openness", 0.5) > 0.7: traits.append("curioso")
        elif psy.get("openness", 0.5) < 0.3: traits.append("conservador")
        if psy.get("conscientiousness", 0.5) > 0.7: traits.append("disciplinado")
        elif psy.get("conscientiousness", 0.5) < 0.3: traits.append("impulsivo")
        if psy.get("ambition", 0.5) > 0.7: traits.append("ambicioso")
        if psy.get("empathy", 0.5) > 0.7: traits.append("empático")
        elif psy.get("empathy", 0.5) < 0.3: traits.append("frío")
        if psy.get("humor", 0.5) > 0.7: traits.append("gracioso")
        if psy.get("creativity", 0.5) > 0.7: traits.append("creativo")
        if psy.get("stubbornness", 0.5) > 0.7: traits.append("terco")
        if psy.get("flirtiness", 0.5) > 0.7: traits.append("coqueto")
        return ", ".join(traits) or "equilibrado"

    def rel_str(rels, other_id, other_name):
        aff = rels.get("affinities", {}).get(other_id, 0)
        encounters = rels.get("encounter_count", {}).get(other_id, 0)
        parts = []
        if encounters > 0: parts.append(f"{encounters} encuentros previos")
        if aff > 0.7: parts.append(f"gran afecto ({aff:.1f})")
        elif aff > 0.4: parts.append(f"simpatía ({aff:.1f})")
        elif aff > 0: parts.append(f"indiferencia ({aff:.1f})")
        if other_id in rels.get("romantic_targets", []): parts.append("interés romántico")
        if other_id in rels.get("rivals", []): parts.append("RIVAL")
        if rels.get("partner_id") == other_id: parts.append("PAREJA")
        if other_id in rels.get("rejected_by", []): parts.append("fue rechazado/a")
        return ", ".join(parts) or "primer encuentro"

    def partner_name(ind, all_inds):
        pid = ind.get("relationships", {}).get("partner_id")
        if not pid: return "nadie"
        if all_inds:
            p = all_inds.get(pid)
            if p: return p.get("identity", {}).get("name", "?")
        return "alguien"

    # Contexto adicional
    context_parts = []
    # ¿Misma civilización?
    a_civ = a.get("identity", {}).get("client_id", "a")
    b_civ = b.get("identity", {}).get("client_id", "b")
    if a_civ != b_civ:
        context_parts.append(f"Son de CIVILIZACIONES DISTINTAS. Puede haber desconfianza cultural.")
    if a_cul.get("native_language") != b_cul.get("native_language"):
        context_parts.append(f"Hablan IDIOMAS DISTINTOS ({a_cul.get('native_language')} vs {b_cul.get('native_language')}). Comunicación difícil.")
    if a_bio.get("sex") == b_bio.get("sex") == "male":
        context_parts.append("Dos hombres. Posible competencia territorial o alianza.")
    if a_bio.get("sex") != b_bio.get("sex"):
        context_parts.append("Hombre y mujer. Dinámica de posible atracción o rechazo.")
    if a_bio.get("current_health", 80) < 30:
        context_parts.append(f"{a.get('identity', {}).get('name', '?')} está herido/a y débil.")
    if b_bio.get("current_health", 80) < 30:
        context_parts.append(f"{b.get('identity', {}).get('name', '?')} está herido/a y débil.")

    return {
        "a_name": a.get("identity", {}).get("name", "?"),
        "a_sex": a_bio.get("sex", "?"),
        "a_age": a_bio.get("age_years", 25),
        "a_lang": a_cul.get("native_language", "?"),
        "a_prof": a.get("economic", {}).get("profession", "?"),
        "a_personality": personality_str(a_psy),
        "a_health": a_bio.get("current_health", 80),
        "a_hunger": a_bio.get("hunger", 0),
        "a_fatigue": a_bio.get("fatigue", 0),
        "a_mood": a_psy.get("current_mood", "neutral"),
        "a_happiness": a_psy.get("happiness", 0.5),
        "a_attractiveness": a_psy.get("attractiveness", 0.5),
        "a_aggression": a_psy.get("aggression", 0.3),
        "a_jealousy": a_psy.get("jealousy", 0.3),
        "a_fears": ", ".join(a_psy.get("fears", [])) or "ninguno conocido",
        "a_desires": ", ".join(a_psy.get("dreams", [])) or "ninguno expresado",
        "a_secrets": ", ".join(a_psy.get("secrets", [])) or "ninguno",
        "a_knowledge": ", ".join(a.get("knowledge", [])) or "nada especial",
        "a_memories": "; ".join(a.get("memory", {}).get("short_term", [])[-5:]) or "ninguna",
        "a_rel_to_b": rel_str(a_rels, b_id, b.get("identity", {}).get("name", "?")),
        "a_partner": partner_name(a, all_individuals),
        "a_traumas": ", ".join(a_psy.get("traumas", [])) or "ninguno",
        "b_name": b.get("identity", {}).get("name", "?"),
        "b_sex": b_bio.get("sex", "?"),
        "b_age": b_bio.get("age_years", 25),
        "b_lang": b_cul.get("native_language", "?"),
        "b_prof": b.get("economic", {}).get("profession", "?"),
        "b_personality": personality_str(b_psy),
        "b_health": b_bio.get("current_health", 80),
        "b_mood": b_psy.get("current_mood", "neutral"),
        "b_happiness": b_psy.get("happiness", 0.5),
        "b_attractiveness": b_psy.get("attractiveness", 0.5),
        "b_aggression": b_psy.get("aggression", 0.3),
        "b_fears": ", ".join(b_psy.get("fears", [])) or "ninguno conocido",
        "b_desires": ", ".join(b_psy.get("dreams", [])) or "ninguno expresado",
        "b_knowledge": ", ".join(b.get("knowledge", [])) or "nada especial",
        "b_memories": "; ".join(b.get("memory", {}).get("short_term", [])[-5:]) or "ninguna",
        "b_rel_to_a": rel_str(b_rels, a_id, a.get("identity", {}).get("name", "?")),
        "b_partner": partner_name(b, all_individuals),
        "context": "\n".join(context_parts) or "Sin contexto especial.",
    }


def apply_conversation_results(a, b, conv, logger=None):
    """Aplica todos los resultados de una conversación a ambos individuos."""
    a_id = a["identity"]["id"]
    b_id = b["identity"]["id"]
    a_name = a.get("identity", {}).get("name", "?")
    b_name = b.get("identity", {}).get("name", "?")
    a_rels = a.setdefault("relationships", {"affinities": {}, "romantic_targets": [], "rivals": [], "partner_id": None, "children_ids": [], "rejected_by": []})
    b_rels = b.setdefault("relationships", {"affinities": {}, "romantic_targets": [], "rivals": [], "partner_id": None, "children_ids": [], "rejected_by": []})
    import random

    outcome = conv.get("outcome", "")

    # Dialogue log
    if logger:
        for line in conv.get("dialogue", []):
            logger.info(f"  💬 {line}")
        # Internal thoughts
        thoughts = conv.get("internal_thoughts", {})
        for name, thought in thoughts.items():
            if thought:
                logger.info(f"  💭 {name} piensa: {thought}")
        if outcome:
            logger.info(f"  → {outcome}")

    # Knowledge
    k = conv.get("knowledge_exchanged")
    if k and k != "null" and k is not None:
        for ind in [a, b]:
            if k not in ind.get("knowledge", []):
                ind.setdefault("knowledge", []).append(k)
                ind.setdefault("memory", {}).setdefault("short_term", []).append(f"Aprendí '{k}'")
                if logger: logger.info(f"  📚 {ind.get('identity', {}).get('name', '?')} aprendió: {k}")

    k_new = conv.get("new_knowledge_created")
    if k_new and k_new != "null" and k_new is not None:
        a.setdefault("knowledge", []).append(k_new)
        b.setdefault("knowledge", []).append(k_new)
        if logger: logger.info(f"  🔬 Descubrieron: {k_new}")

    # Affinity
    for change_key, rels, target_id in [("affinity_change_a_to_b", a_rels, b_id), ("affinity_change_b_to_a", b_rels, a_id)]:
        val = conv.get(change_key, 0)
        if isinstance(val, (int, float)):
            cur = rels.get("affinities", {}).get(target_id, 0.25)
            rels.setdefault("affinities", {})[target_id] = max(0, min(1, cur + val))
        # Track encounter count
        ec = rels.setdefault("encounter_count", {})
        ec[target_id] = ec.get(target_id, 0) + 1

    # Emotions
    if conv.get("a_emotion"):
        a.setdefault("psychological", {})["current_mood"] = conv["a_emotion"]
    if conv.get("b_emotion"):
        b.setdefault("psychological", {})["current_mood"] = conv["b_emotion"]

    # New desires and fears
    if conv.get("a_new_desire"):
        a.setdefault("psychological", {}).setdefault("dreams", []).append(conv["a_new_desire"])
    if conv.get("b_new_desire"):
        b.setdefault("psychological", {}).setdefault("dreams", []).append(conv["b_new_desire"])
    if conv.get("a_new_fear"):
        a.setdefault("psychological", {}).setdefault("fears", []).append(conv["a_new_fear"])

    # Secrets revealed
    if conv.get("a_secret_revealed"):
        secrets = a.get("psychological", {}).get("secrets", [])
        if secrets:
            revealed = secrets[0]
            b.setdefault("memory", {}).setdefault("short_term", []).append(f"Descubrí el secreto de {a_name}: {revealed}")
            if logger: logger.info(f"  🤫 {b_name} descubrió secreto de {a_name}: {revealed}")

    # Romantic spark
    if conv.get("romantic_spark"):
        if b_id not in a_rels.get("romantic_targets", []):
            a_rels.setdefault("romantic_targets", []).append(b_id)
        if a_id not in b_rels.get("romantic_targets", []):
            b_rels.setdefault("romantic_targets", []).append(a_id)
        if logger: logger.info(f"  💕 Chispa romántica entre {a_name} y {b_name}")
        # Auto-pareja si afinidad mutua alta
        a_aff = a_rels.get("affinities", {}).get(b_id, 0)
        b_aff = b_rels.get("affinities", {}).get(a_id, 0)
        if a_aff > 0.62 and b_aff > 0.62 and not a_rels.get("partner_id") and not b_rels.get("partner_id"):
            a_rels["partner_id"] = b_id
            b_rels["partner_id"] = a_id
            if logger: logger.info(f"  💍 ¡{a_name} y {b_name} son pareja!")

    # Conflict
    if conv.get("conflict"):
        if b_id not in a_rels.get("rivals", []):
            a_rels.setdefault("rivals", []).append(b_id)
        if a_id not in b_rels.get("rivals", []):
            b_rels.setdefault("rivals", []).append(a_id)
        # Daño real
        a_aggro = a.get("psychological", {}).get("aggression", 0.3)
        b_aggro = b.get("psychological", {}).get("aggression", 0.3)
        a_dmg = random.uniform(3, 15) * b_aggro
        b_dmg = random.uniform(3, 15) * a_aggro
        a.setdefault("biological", {})["current_health"] = max(0, a["biological"].get("current_health", 80) - a_dmg)
        b.setdefault("biological", {})["current_health"] = max(0, b["biological"].get("current_health", 80) - b_dmg)
        if logger: logger.info(f"  ⚔️ PELEA: {a_name} (-{a_dmg:.0f}HP) vs {b_name} (-{b_dmg:.0f}HP)")
        # Traumas
        if a_dmg > b_dmg:
            a.setdefault("psychological", {}).setdefault("traumas", []).append(f"Golpeado por {b_name}")
        else:
            b.setdefault("psychological", {}).setdefault("traumas", []).append(f"Golpeado por {a_name}")
        # Muerte en pelea
        for fighter, enemy in [(a, b_name), (b, a_name)]:
            if fighter.get("biological", {}).get("current_health", 1) <= 0:
                fighter.setdefault("meta", {})["alive"] = False
                if logger: logger.info(f"  💀 ¡{fighter.get('identity', {}).get('name', '?')} muere en la pelea!")

    # Health changes (from LLM)
    for ind, key in [(a, "a_health_change"), (b, "b_health_change")]:
        val = conv.get(key, 0)
        if isinstance(val, (int, float)) and not conv.get("conflict"):  # no duplicar si hubo pelea
            ind.setdefault("biological", {})["current_health"] = max(0, min(100, ind["biological"].get("current_health", 80) + val))

    # Friendship
    a_aff_f = a_rels.get("affinities", {}).get(b_id, 0)
    if a_aff_f > 0.5:
        friends = a.setdefault("social", {}).setdefault("friends", [])
        if b_id not in [f.get("id") if isinstance(f, dict) else f for f in friends]:
            friends.append({"id": b_id, "closeness": a_aff_f})

    # Memories
    a.setdefault("memory", {}).setdefault("short_term", []).append(f"Encontré a {b_name}: {outcome}")
    b.setdefault("memory", {}).setdefault("short_term", []).append(f"Encontré a {a_name}: {outcome}")
    # Trim memories
    for ind in [a, b]:
        mem = ind.get("memory", {}).get("short_term", [])
        if len(mem) > 20:
            ind["memory"]["short_term"] = mem[-20:]

    return {
        "conflict": conv.get("conflict", False),
        "romantic": conv.get("romantic_spark", False),
        "outcome": outcome,
        "pregnancy": _check_pregnancy(a, b, conv, logger),
        "creation": _process_creation(a, b, conv, logger),
    }


def _check_pregnancy(a, b, conv, logger=None, policy=None):
    """Verifica si esta interacción produce un embarazo."""
    import random
    a_bio = a.get("biological", {})
    b_bio = b.get("biological", {})
    a_rels = a.get("relationships", {})
    b_rels = b.get("relationships", {})
    a_id = a["identity"]["id"]
    b_id = b["identity"]["id"]

    # Determinar quién es mujer y quién hombre
    female, male = None, None
    if a_bio.get("sex") == "female" and b_bio.get("sex") == "male":
        female, male = a, b
    elif a_bio.get("sex") == "male" and b_bio.get("sex") == "female":
        female, male = b, a
    else:
        return None  # mismo sexo, no hay embarazo

    f_bio = female.get("biological", {})
    f_rels = female.get("relationships", {})
    m_id = male["identity"]["id"]
    f_id = female["identity"]["id"]

    # Condiciones para embarazo:
    # 1. Mujer en edad fértil y sana
    if not _pget(policy, "reproduction.human_enabled", True):
        return None
    min_age = _pnum(policy, "reproduction.female_min_age", 16)
    max_age = _pnum(policy, "reproduction.female_max_age", 45)
    min_health = _pnum(policy, "reproduction.min_health", 40)
    if not (min_age < f_bio.get("age_years", 0) < max_age and f_bio.get("current_health", 0) > min_health):
        return None
    # 2. No embarazada ya
    if female.get("_pregnant"):
        return None
    # 3. Afinidad mutua suficiente
    f_aff = f_rels.get("affinities", {}).get(m_id, 0)
    m_aff = male.get("relationships", {}).get("affinities", {}).get(f_id, 0)
    min_affinity = _pnum(policy, "reproduction.min_affinity", 0.48)
    if f_aff < min_affinity or m_aff < min_affinity:
        return None
    # 4. Al menos uno tiene romantic_spark o son pareja
    is_couple = f_rels.get("partner_id") == m_id
    has_spark = (
        m_id in f_rels.get("romantic_targets", []) or
        f_id in male.get("relationships", {}).get("romantic_targets", [])
    )
    if not is_couple and not has_spark:
        return None
    # 5. Número de encuentros positivos >= 3
    encounters = f_rels.get("encounter_count", {}).get(m_id, 0)
    min_encounters = int(_pnum(policy, "reproduction.min_encounters", 2))
    if encounters < min_encounters and not is_couple:
        return None
    # 6. Probabilidad basada en fertilidad
    fertility = f_bio.get("fertility", 0.5)
    chance = fertility * (
        _pnum(policy, "reproduction.couple_chance_multiplier", 0.55)
        if is_couple else
        _pnum(policy, "reproduction.romantic_chance_multiplier", 0.42)
    )
    if random.random() > chance:
        return None

    # ¡EMBARAZO!
    female["_pregnant"] = True
    female["_pregnant_partner"] = m_id
    female["_pregnant_tick"] = 0  # contador de ticks de embarazo
    f_name = female.get("identity", {}).get("name", "?")
    m_name = male.get("identity", {}).get("name", "?")

    # Si no eran pareja, ahora lo son
    if not is_couple:
        f_rels["partner_id"] = m_id
        male.get("relationships", {})["partner_id"] = f_id

    if logger:
        logger.info(f"  🤰 ¡{f_name} está embarazada de {m_name}!")
    female.setdefault("memory", {}).setdefault("short_term", []).append(f"Estoy embarazada de {m_name}")
    male.setdefault("memory", {}).setdefault("short_term", []).append(f"{f_name} está esperando un hijo mío")

    return {"mother": f_id, "father": m_id, "mother_name": f_name, "father_name": m_name}


def _process_creation(a, b, conv, logger=None):
    """Procesa si la conversación produjo la creación de un objeto."""
    created = conv.get("object_created")
    if not created or created == "null" or created is None:
        return None

    obj = {
        "name": created if isinstance(created, str) else created.get("name", "objeto"),
        "creator_a": a.get("identity", {}).get("name", "?"),
        "creator_b": b.get("identity", {}).get("name", "?"),
        "type": conv.get("object_type", "herramienta"),
    }

    # Ambos recuerdan la creación
    for ind in [a, b]:
        ind.setdefault("memory", {}).setdefault("short_term", []).append(f"Creamos: {obj['name']}")
        ind.setdefault("possessions", []).append(obj["name"])

    if logger:
        logger.info(f"  🔨 Crearon: {obj['name']}")

    return obj


class Individual:
    """Wrapper para acceder a datos de un individuo."""
    def __init__(self, data=None):
        self.data = data or {}

    def summary(self):
        d = self.data
        name = d.get("identity", {}).get("name", "?")
        age = d.get("biological", {}).get("age_years", "?")
        prof = d.get("economic", {}).get("profession", "?")
        mood = d.get("psychological", {}).get("current_mood", "?")
        health = d.get("biological", {}).get("current_health", "?")
        return f"{name} ({age:.0f}a, {prof}, {mood}, HP:{health:.0f})"
