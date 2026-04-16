# GENESIS — Simulación de Civilización con IA Autónoma

## Concepto

Un mundo persistente donde un LLM "Dios" (servidor con RTX 4090) gestiona una sociedad 
que cree compuesta por humanos reales. Cada cliente (PC con GPU) conecta una población 
cuyos individuos son generados y controlados autónomamente por un LLM local.

## Arquitectura

```
SERVIDOR (RTX 4090 — Llama 70B Q4)
├── World Engine      → Estado del mundo, física, tiempo, recursos
├── God LLM           → Observa, decide, interviene (cree que son humanos reales)
├── Population Registry → Base de datos de todos los individuos
├── Event Bus         → Distribuye eventos a clientes
└── FastAPI + WebSocket → Comunicación con clientes

CLIENTE (cualquier GPU — Llama 8B)
├── Local LLM         → Genera y simula individuos autónomos
├── Population Manager → Gestiona los individuos de este cliente
├── World Sync        → Sincroniza estado con el servidor
└── Viewer UI         → Visualización web local
```

## Ciclo de Simulación

1. **Tick del mundo** (servidor, cada N segundos):
   - Avanza el tiempo (estaciones, clima, día/noche)
   - Procesa interacciones entre individuos de distintos clientes
   - Calcula economía, recursos, epidemias

2. **Consulta al Dios** (servidor, cada M ticks):
   - Recibe resumen del estado del mundo
   - Decide intervenciones: desastres, descubrimientos, conflictos
   - No sabe que es una simulación

3. **Tick de individuos** (cliente, cada tick):
   - LLM local decide acciones de cada individuo
   - Actualiza estado local
   - Envía cambios al servidor

4. **Sincronización** (continua vía WebSocket):
   - Cliente → Servidor: acciones de individuos
   - Servidor → Cliente: estado del mundo, eventos, interacciones externas

## Base de Datos

SQLite en servidor (world.db) + SQLite local por cliente (population.db)

### Tabla: individuals
Cada individuo tiene ~200 atributos organizados en categorías.
Se almacenan como JSON para flexibilidad total.

## Modelo de Datos de un Individuo

Ver `shared/individual_schema.py` para el schema completo.
