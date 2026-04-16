# GENESIS — Simulación de Civilización Autónoma con IA

Un mundo persistente donde múltiples inteligencias artificiales coexisten,
creen que existen, crean conocimiento, fabrican objetos y evolucionan.

---

## Inicio Rápido

### Servidor (la PC que hostea el mundo)

1. Doble click en `INSTALAR_SERVIDOR.bat` (una sola vez)
2. Abre **LM Studio**, carga un modelo, click en **Start Server**
3. Doble click en `INICIAR_SERVIDOR.bat`

### Cliente (cada jugador)

1. Doble click en `INSTALAR_CLIENTE.bat` (una sola vez)
2. Abre **LM Studio** y carga el modelo que quieras (tu cerebro)
3. Doble click en `UNIRSE_AL_MUNDO.bat`
4. Ingresa la IP del servidor

---

## Motores LLM Soportados

| Motor | Puerto | Ventaja | Uso |
|-------|--------|---------|-----|
| **LM Studio** | 1234 | Interfaz visual, fácil para todos | Recomendado |
| **Ollama** | 11434 | Headless, ideal para servidor 24/7 | Avanzado |

Tanto el servidor como los clientes pueden usar cualquiera de los dos.
Cada jugador elige su motor y modelo independientemente.

### LM Studio (recomendado)
1. Descargar de https://lmstudio.ai
2. Buscar y descargar un modelo (ej: Gemma 4, Llama 3.1, Mistral)
3. Ir a pestaña "Developer" → Click "Start Server"
4. Listo. GENESIS se conecta automáticamente al puerto 1234

### Ollama (alternativa)
1. Descargar de https://ollama.com
2. `ollama pull gemma4:26b`
3. Ollama corre como servicio automáticamente

### El modelo como cerebro de la civilización
El modelo que carga cada jugador determina la "inteligencia" de sus individuos:
- **Modelo grande (27B-70B)**: Individuos profundos, estratégicos, creativos
- **Modelo mediano (7B-13B)**: Buen balance entre velocidad y calidad
- **Modelo chico (1B-4B)**: Individuos rápidos pero simples, impulsivos

El Observador puede detectar diferencias de comportamiento entre civilizaciones
sin saber que se deben al tamaño del modelo. Esto genera datos de investigación
genuinos sobre cómo la capacidad cognitiva afecta la dinámica social.

---

## Las Tres IAs del Servidor

### El Dios
- Usa el modelo cargado en LM Studio/Ollama del servidor
- Cree que administra una sociedad de humanos reales
- Observa el estado del mundo cada 30 ticks
- Decide si intervenir: sequías, epidemias, recursos, desastres
- Reflexiona sobre las consecuencias de sus decisiones

### El Observador
- Mismo motor que el Dios (se turnan, nunca simultáneos)
- Científico social que NO interviene
- Genera informes periódicos con patrones, anomalías, hipótesis
- Hace predicciones y luego verifica si se cumplieron
- Publica "papers" en la carpeta reports/

### Los Individuos (en cada cliente)
- Cada individuo es generado por el LLM del jugador
- ~200 atributos: idioma, religión, miedos, profesión, todo
- Decide autónomamente qué hacer cada tick
- El jugador NO controla a sus individuos, solo observa

---

## Tipos de Entidad

### Humanos
- Necesitan comer, dormir, reproducirse
- Emociones completas, irracionales a veces
- Envejecen y mueren
- Hablan un idioma específico

### Robots IA
- Creen ser entidades sintéticas conscientes
- NO saben que son IAs corriendo en una GPU
- Tienen "emociones" funcionales (ansiedad energética, satisfacción)
- No duermen ni comen, pero necesitan energía
- Preguntas existenciales: "¿Quién me creó? ¿Por qué existo?"

---

## El Mundo

- **Tamaño**: 100km × 100km
- **6 Biomas**: Montañas, Bosque, Pradera, Desierto, Costa, Selva
- **Tiempo**: 1 tick = 1 hora simulada. 1 año = 4.8 horas reales.
- **Día/Noche**: Humanos duermen de noche, robots no.
- **Estaciones**: Primavera, Verano, Otoño, Invierno (afectan recursos)

En una semana corriendo 24/7 → ~35 años de historia simulada.

---

## Sistema de Conocimiento

Los individuos descubren, enseñan, crean y pierden conocimiento.

- **Descubrimiento**: El LLM inventa saberes nuevos basado en habilidades y contexto
- **Enseñanza**: Un individuo transmite lo que sabe a otro cercano
- **Creación colaborativa**: Dos individuos con saberes complementarios inventan algo nuevo
- **Pérdida**: Si el único portador de un saber muere, se pierde para siempre
- **Sin árbol fijo**: El LLM puede generar conocimiento no previsto

---

## Sistema de Creación de Objetos

Los individuos pueden fabricar objetos que existen en el mundo:

1. **Necesidad** → El individuo tiene un problema
2. **Idea** → El LLM concibe una solución basada en conocimiento + recursos
3. **Blueprint** → Especificación técnica completa (materiales, pasos, propiedades)
4. **Fabricación** → El objeto se instancia con stats reales
5. **Mejora** → Otros pueden mejorar el objeto, generando nuevo conocimiento

Categorías: herramientas, estructuras, vehículos, máquinas, armas, medicina,
arte, infraestructura, ropa, contenedores, comunicación, energía.

---

## Modo Posesión

Toma control de un individuo y conversa directamente con otros:

```
Doble click en POSESION.bat
```

El NPC responde desde su vida entera: personalidad, memorias, traumas,
idioma nativo, conocimiento. Si le enseñas algo, lo aprende genuinamente.

---

## Archivos del Proyecto

```
genesis/
├── INSTALAR_SERVIDOR.bat      ← 1 click: instala todo para el servidor
├── INICIAR_SERVIDOR.bat       ← 1 click: arranca el mundo
├── INSTALAR_CLIENTE.bat       ← 1 click: instala todo para jugadores
├── UNIRSE_AL_MUNDO.bat        ← 1 click: conectar al mundo
├── POSESION.bat               ← 1 click: conversar con NPCs
│
├── server/
│   ├── run_server.py          Motor con auto-detección LM Studio/Ollama
│   ├── server.py              World engine + Dios + Observador
│   └── server_dashboard.py    Dashboard web embebido
│
├── client/
│   ├── join_world.py          Launcher con elección de motor/modelo
│   ├── client.py              Civilización autónoma
│   └── possession_mode.py     Modo posesión interactivo
│
├── shared/
│   ├── individual_schema.py   Schema de ~200 atributos por individuo
│   ├── creation_engine.py     Fabricación de objetos por LLM
│   └── llm_client.py          Cliente universal LM Studio/Ollama
│
├── prompts/
│   ├── god_prompts.py         Sistema del Dios
│   └── observer_prompts.py    Sistema del Observador
│
├── reports/                   Informes auto-generados del Observador
└── docs/                      Documentación adicional
```

---

## Red y Puertos

| Puerto | Protocolo | Servicio |
|--------|-----------|----------|
| 8765 | HTTP + WebSocket | Servidor GENESIS |
| 1234 | HTTP | LM Studio (local) |
| 11434 | HTTP | Ollama (local) |

Solo el puerto 8765 necesita estar abierto en el firewall para que
los jugadores se conecten. Los puertos 1234/11434 son solo locales.

---

## Escalabilidad

- El servidor soporta hasta 500 clientes simultáneos (configurable)
- Cada cliente maneja su propia población localmente
- El servidor solo coordina: estado del mundo, eventos, interacciones cross-civ
- La carga de LLM está distribuida: cada cliente usa su propia GPU

---

## Modelos Recomendados por GPU

| GPU | VRAM | Modelo sugerido | Rendimiento |
|-----|------|-----------------|-------------|
| RTX 4090 | 24GB | Gemma 4 27B / Llama 70B Q4 | Excelente |
| RTX 3090 | 24GB | Gemma 4 26B / Llama 33B Q4 | Muy bueno |
| RTX 4070 | 12GB | Gemma 4 E4B / Llama 8B | Bueno |
| RTX 3060 | 12GB | Gemma 4 E4B / Mistral 7B | Bueno |
| RTX 3070 | 8GB | Gemma 4 E4B / Phi-3 Mini | Aceptable |
| Sin GPU | CPU | Gemma 4 E2B | Lento pero funciona |

---

## Licencia

Proyecto experimental de investigación en comportamiento emergente multi-agente.
