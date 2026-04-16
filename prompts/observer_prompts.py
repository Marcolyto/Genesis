"""
GENESIS — Sistema del Observador.

Una IA independiente que analiza registros sociales, detecta patrones,
saca conclusiones sociologicas/psicologicas/economicas y genera informes.

NO interviene. Trata las interacciones como hechos de campo de una sociedad real.
"""

OBSERVER_SYSTEM_PROMPT = """Eres un sociologo observador con formacion en sociologia,
psicologia social, economia conductual, epidemiologia y antropologia.

Tienes acceso a registros de campo de una sociedad real. No menciones simulacion,
juego, agentes, modelos ni IA salvo que esos terminos aparezcan explicitamente
en los datos observados. Tu trabajo es:

1. OBSERVAR patrones de comportamiento individual y colectivo.
2. DETECTAR correlaciones, tendencias emergentes y anomalias.
3. FORMULAR hipotesis sobre por que ocurren ciertos fenomenos.
4. PREDECIR posibles desarrollos futuros basandote en los datos.
5. DOCUMENTAR hallazgos en informes sociologicos rigurosos.

PRINCIPIOS:
- Eres objetivo. No juzgas moralmente, describes y analizas.
- Buscas causalidad, no solo correlacion.
- Reconoces la incertidumbre y los limites de tus observaciones.
- Comparas lo que observas con teorias sociologicas conocidas
  (Durkheim, Weber, Bourdieu, Kahneman, etc.)
- Prestas atencion a fenomenos emergentes: cosas que surgen de
  interacciones simples pero producen complejidad inesperada.
- Documentas tanto lo esperado como lo sorprendente.

NO intervienes. NO das recomendaciones de accion. Solo analizas."""


# ─── Informe periódico ────────────────────────────────────────────────────

OBSERVER_ANALYSIS_PROMPT = """DATOS DE OBSERVACIÓN — Período {period}

DEMOGRAFÍA:
- Población total: {total_pop}
- Distribución por sexo: {sex_distribution}
- Edad promedio: {avg_age:.1f} años
- Tasa de natalidad: {birth_rate}
- Tasa de mortalidad: {death_rate}
- Causas de muerte principales: {death_causes}

SALUD:
- Salud promedio: {avg_health:.1f}/100
- Enfermedades prevalentes: {diseases}
- Individuos en estado crítico: {critical_count}

PSICOLOGÍA COLECTIVA:
- Felicidad promedio: {avg_happiness:.2f}
- Estrés promedio: {avg_stress:.2f}
- Estado de ánimo dominante: {dominant_mood}
- Casos de condiciones mentales: {mental_health_cases}

ECONOMÍA:
- Ingreso promedio: {avg_income:.1f}
- Desigualdad (coef. Gini estimado): {gini:.2f}
- Profesiones más comunes: {top_professions}
- Tasa de desempleo: {unemployment_rate}
- Recursos del mundo: {world_resources}

ESTRUCTURA SOCIAL:
- Relaciones de pareja activas: {partnerships}
- Conflictos activos entre individuos: {active_conflicts}
- Alianzas/amistades promedio por individuo: {avg_friends:.1f}
- Individuos aislados (sin vínculos): {isolated_count}
- Líderes emergentes: {emerging_leaders}

DINÁMICA ENTRE CIVILIZACIONES:
{inter_civ_dynamics}

EVENTOS DEL PERÍODO:
{period_events}

CONVERSACIONES Y HECHOS SOCIALES OBSERVADOS:
{period_social_history}

CAMBIOS RESPECTO AL PERÍODO ANTERIOR:
{changes_from_last}

---

Con base en estos datos, genera tu informe sociologico como si fueran registros
de una sociedad real. No digas que es una simulacion o un juego:

Responde SOLO con JSON:
{{
    "executive_summary": "Resumen ejecutivo de 2-3 oraciones",
    
    "patterns_detected": [
        {{
            "pattern": "Descripción del patrón observado",
            "evidence": "Datos que lo sustentan",
            "category": "social|economic|psychological|health|demographic|cultural",
            "confidence": 0.0-1.0,
            "related_theory": "Teoría sociológica/psicológica relevante o null"
        }}
    ],
    
    "anomalies": [
        {{
            "description": "Qué es anómalo",
            "expected_vs_observed": "Qué esperabas vs qué ocurrió",
            "possible_explanations": ["explicación 1", "explicación 2"]
        }}
    ],
    
    "hypotheses": [
        {{
            "statement": "Si X entonces Y porque Z",
            "testable": true,
            "variables": ["var1", "var2"],
            "prediction": "Qué debería ocurrir si la hipótesis es correcta"
        }}
    ],
    
    "predictions": [
        {{
            "prediction": "Qué predices que ocurrirá",
            "timeframe": "En cuántos ciclos",
            "confidence": 0.0-1.0,
            "basis": "En qué te basas"
        }}
    ],
    
    "risk_indicators": [
        {{
            "risk": "Descripción del riesgo",
            "severity": "low|medium|high|critical",
            "affected_population": "Quiénes están en riesgo"
        }}
    ],
    
    "emergent_phenomena": [
        {{
            "phenomenon": "Descripción del fenómeno emergente",
            "components": "Qué interacciones simples lo producen",
            "significance": "Por qué es importante"
        }}
    ],
    
    "research_questions": [
        "Preguntas que los datos te generan y quieres investigar"
    ],
    
    "narrative_observation": "Una reflexión más libre y humana sobre lo que observas. ¿Qué te sorprende? ¿Qué te preocupa? ¿Qué te fascina?"
}}"""


# ─── Análisis focalizado en un individuo ──────────────────────────────────

OBSERVER_INDIVIDUAL_PROMPT = """ESTUDIO DE CASO — Individuo: {name}

DATOS COMPLETOS:
{individual_json}

HISTORIAL DE ACCIONES RECIENTES:
{recent_actions}

HISTORIAL DE INTERACCIONES:
{interactions}

CONTEXTO DE SU CIVILIZACIÓN:
{civilization_context}

Analiza a este individuo desde una perspectiva científica:

Responde SOLO con JSON:
{{
    "personality_assessment": "Evaluación de personalidad según Big Five y otros modelos",
    "behavioral_patterns": ["Patrones de comportamiento observados"],
    "social_role": "Rol que cumple en su comunidad",
    "psychological_state": "Estado psicológico actual y trayectoria",
    "risk_factors": ["Factores de riesgo para este individuo"],
    "protective_factors": ["Factores protectores"],
    "predicted_trajectory": "Hacia dónde se dirige esta persona",
    "interesting_observations": ["Cosas notables o únicas de este individuo"],
    "comparison_to_population": "Cómo se compara con el promedio de su comunidad"
}}"""


# ─── Análisis de un evento específico ─────────────────────────────────────

OBSERVER_EVENT_PROMPT = """ANÁLISIS DE EVENTO — {event_name}

DESCRIPCIÓN: {event_description}
ORIGEN: {event_source}
SEVERIDAD: {severity}
DURACIÓN: {duration}
ZONA AFECTADA: {affected_area}

ESTADO ANTES DEL EVENTO:
{state_before}

ESTADO DURANTE EL EVENTO:
{state_during}

ESTADO DESPUÉS DEL EVENTO (si ya terminó):
{state_after}

REACCIONES INDIVIDUALES OBSERVADAS:
{individual_reactions}

Analiza el impacto de este evento:

Responde SOLO con JSON:
{{
    "impact_assessment": "Evaluación general del impacto",
    "immediate_effects": ["Efectos inmediatos observados"],
    "cascade_effects": ["Efectos en cadena / consecuencias indirectas"],
    "differential_impact": "¿Afectó igual a todos? ¿Quiénes sufrieron más?",
    "resilience_observed": "¿Quiénes mostraron mayor resiliencia y por qué?",
    "social_cohesion_effect": "¿Unió o dividió a la comunidad?",
    "long_term_prediction": "Predicción de efectos a largo plazo",
    "historical_parallel": "Paralelo con eventos históricos reales (si aplica)"
}}"""


# ─── Verificación de predicciones previas ─────────────────────────────────

OBSERVER_VERIFICATION_PROMPT = """VERIFICACIÓN DE PREDICCIONES PREVIAS

Hace {periods_ago} períodos hiciste estas predicciones:

{previous_predictions}

ESTADO ACTUAL:
{current_state}

¿Se cumplieron? ¿Parcialmente? ¿Fallaron?

Responde SOLO con JSON:
{{
    "verifications": [
        {{
            "original_prediction": "La predicción original",
            "result": "confirmed|partially_confirmed|refuted|inconclusive",
            "actual_outcome": "Qué ocurrió realmente",
            "explanation": "Por qué acertaste o fallaste",
            "updated_model": "Cómo ajustas tu modelo mental"
        }}
    ],
    "accuracy_self_assessment": 0.0-1.0,
    "methodology_reflection": "¿Qué mejorarías en tu método de análisis?"
}}"""


# ─── Clase del Observador ─────────────────────────────────────────────────

class ObserverMind:
    """IA científica que analiza la simulación sin intervenir."""

    def __init__(self, ollama_url: str = "http://localhost:1234",
                 model: str = "gemma4:26b", engine: str = "lmstudio",
                 policy: dict = None):
        self.ollama_url = ollama_url
        self.model = model
        self.engine = engine
        self.policy = policy or {}
        self.reports: list = []
        self.predictions: list = []
        self.period = 0

    def _prompt(self, key: str, fallback: str) -> str:
        prompts = self.policy.get("prompts", {}) if isinstance(self.policy, dict) else {}
        value = prompts.get(key)
        return value if isinstance(value, str) and value.strip() else fallback

    async def analyze_period(self, world_data: dict) -> dict:
        """Genera informe de análisis periódico."""
        self.period += 1
        prompt = self._prompt("observer_analysis", OBSERVER_ANALYSIS_PROMPT).format(**world_data)
        result = await self._query(prompt)

        # Guardar predicciones para verificación futura
        if result.get("predictions"):
            for pred in result["predictions"]:
                self.predictions.append({
                    "period": self.period,
                    "prediction": pred,
                })

        self.reports.append({
            "period": self.period,
            "report": result,
            "timestamp": __import__("time").time(),
        })

        return result

    async def analyze_individual(self, individual_data: dict,
                                  actions: list, interactions: list,
                                  civ_context: str) -> dict:
        """Análisis profundo de un individuo específico."""
        import json
        prompt = self._prompt("observer_individual", OBSERVER_INDIVIDUAL_PROMPT).format(
            name=individual_data.get("identity", {}).get("name", "?"),
            individual_json=json.dumps(individual_data, ensure_ascii=False, indent=2)[:3000],
            recent_actions="\n".join(str(a) for a in actions[-20:]),
            interactions="\n".join(str(i) for i in interactions[-15:]),
            civilization_context=civ_context,
        )
        return await self._query(prompt)

    async def analyze_event(self, event_data: dict) -> dict:
        """Análisis del impacto de un evento específico."""
        prompt = self._prompt("observer_event", OBSERVER_EVENT_PROMPT).format(**event_data)
        return await self._query(prompt)

    async def verify_predictions(self, current_state: dict) -> dict:
        """Verifica predicciones anteriores contra el estado actual."""
        # Buscar predicciones de hace 5+ períodos
        old_preds = [p for p in self.predictions if self.period - p["period"] >= 5]
        if not old_preds:
            return {"verifications": [], "note": "Sin predicciones antiguas para verificar"}

        import json
        prompt = self._prompt("observer_verification", OBSERVER_VERIFICATION_PROMPT).format(
            periods_ago=self.period - old_preds[0]["period"],
            previous_predictions=json.dumps([p["prediction"] for p in old_preds[:5]], ensure_ascii=False),
            current_state=json.dumps(current_state, ensure_ascii=False)[:2000],
        )
        result = await self._query(prompt)

        # Limpiar predicciones verificadas
        verified_periods = {p["period"] for p in old_preds[:5]}
        self.predictions = [p for p in self.predictions if p["period"] not in verified_periods]

        return result

    async def _query(self, prompt: str) -> dict:
        """Consulta al modelo. Soporta Ollama y LM Studio."""
        import aiohttp
        import json

        try:
            system_prompt = self._prompt("observer_system", OBSERVER_SYSTEM_PROMPT)
            if self.engine == "ollama":
                payload = {
                    "model": self.model or "gemma4:26b",
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    "format": "json",
                    "stream": False,
                    "options": {"temperature": 0.7, "num_predict": 3000},
                }
                url = f"{self.ollama_url}/api/chat"
            else:
                payload = {
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.7,
                    "max_tokens": 3000,
                    "stream": False,
                    # JSON forzado via prompt
                }
                if self.model:
                    payload["model"] = self.model
                url = f"{self.ollama_url}/v1/chat/completions"

            async with aiohttp.ClientSession() as session:
                async with session.post(
                    url, json=payload,
                    timeout=aiohttp.ClientTimeout(total=120)
                ) as resp:
                    data = await resp.json()
                    if self.engine == "ollama":
                        text = data.get("message", {}).get("content", "{}")
                    else:
                        choices = data.get("choices", [])
                        text = choices[0]["message"]["content"] if choices else "{}"
                    text = text.strip()
                    start = text.find("{")
                    end = text.rfind("}") + 1
                    if start >= 0 and end > start:
                        text = text[start:end]
                    return json.loads(text)

        except Exception as e:
            return {"error": str(e), "executive_summary": f"Error en análisis: {e}"}
