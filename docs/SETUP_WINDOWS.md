# GENESIS — Guía de Instalación (Windows + Gemma 4)

## Tres IAs, tres roles

| Rol | Qué hace | Modelo | Dónde |
|-----|----------|--------|-------|
| **DIOS** | Gestiona el mundo, introduce eventos | `gemma4:31b` | Servidor (4090) |
| **OBSERVADOR** | Analiza, detecta patrones, predice | `gemma4:26b` | Servidor (4090) |
| **INDIVIDUOS** | Simula cada humano autónomamente | `gemma4:26b` | Cliente (3090+) |

El Dios y el Observador comparten la 4090 pero NUNCA se ejecutan al mismo tiempo
(se turnan). El Dios corre cada 30 ticks, el Observador cada 60 ticks.

---

## 1. Instalar Ollama en Windows

Descargar de: https://ollama.com/download/windows

Ejecutar el instalador. Ollama corre como servicio en segundo plano.
Verificar en PowerShell:

```powershell
ollama --version
```

### Descargar modelos

**En el SERVIDOR (4090 — 24GB VRAM):**
```powershell
# Dios — modelo denso grande
ollama pull gemma4:31b

# Observador — modelo MoE eficiente
ollama pull gemma4:26b
```

**En cada CLIENTE (3090 — 24GB VRAM):**
```powershell
# Individuos — MoE, eficiente, muy capaz
ollama pull gemma4:26b
```

**Si tu cliente tiene menos VRAM (8-12GB):**
```powershell
# Alternativa ligera
ollama pull gemma4:e4b
```

### Configurar contexto extendido (IMPORTANTE)

Gemma 4 soporta 256K de contexto pero Ollama por defecto usa 4K.
Crear modelo con contexto extendido:

```powershell
# Crear archivo Modelfile
echo "FROM gemma4:26b`nPARAMETER num_ctx 32768`nPARAMETER num_gpu 99" > Modelfile
ollama create gemma4-genesis -f Modelfile
```

---

## 2. Instalar Python y dependencias

### Python 3.11+
Descargar de: https://www.python.org/downloads/
Marcar "Add Python to PATH" durante instalación.

### Dependencias
```powershell
pip install fastapi uvicorn[standard] websockets ollama aiosqlite aiohttp rich
```

---

## 3. Configurar red (para multi-PC)

### En el servidor:
Abrir puerto 8765 en Firewall de Windows:

```powershell
# PowerShell como administrador
New-NetFirewallRule -DisplayName "GENESIS Server" -Direction Inbound -Port 8765 -Protocol TCP -Action Allow
```

### Encontrar tu IP local:
```powershell
ipconfig
# Buscar IPv4 Address, ej: 192.168.1.100
```

### Hacer que Ollama acepte conexiones externas (si el cliente necesita 
### usar el Ollama del servidor para el observador):
```powershell
# Variable de entorno (PowerShell)
$env:OLLAMA_HOST = "0.0.0.0"
# Reiniciar servicio Ollama
```

---

## 4. Estructura del proyecto

```
genesis/
├── server/
│   └── server.py          # Motor del mundo + Dios + Observador
├── client/
│   └── client.py          # Civilización de individuos autónomos  
├── shared/
│   └── individual_schema.py   # Schema del humano simulado
├── prompts/
│   ├── god_prompts.py     # Prompts del Dios
│   └── observer_prompts.py    # Prompts del Observador
├── reports/               # Informes del Observador (auto-generados)
├── logs/                  # Logs del mundo
└── docs/
    └── SETUP_WINDOWS.md   # Este archivo
```

---

## 5. Iniciar el servidor

```powershell
cd genesis\server
python server.py
```

Deberías ver:
```
╔══════════════════════════════════════════════════╗
║          🌍 GENESIS WORLD SERVER 🌍              ║
║  Un mundo donde la IA cree que somos reales      ║
╚══════════════════════════════════════════════════╝

INFO: 🌍 Mundo GENESIS inicializado
INFO: ✝ Dios inicializado — gemma4:31b
INFO: 🔬 Observador inicializado — gemma4:26b
INFO: ▶ Loop del mundo iniciado
INFO: Uvicorn running on http://0.0.0.0:8765
```

### Verificar:
Abrir navegador en: `http://localhost:8765/status`

---

## 6. Conectar un cliente

En otra PC (o otra terminal del mismo PC):

```powershell
cd genesis\client
python client.py --name "Los Andinos" --server ws://192.168.1.100:8765/ws
```

Si es en la misma máquina:
```powershell
python client.py --name "Los Andinos" --server ws://localhost:8765/ws
```

### Múltiples clientes:
```powershell
# PC 2
python client.py --name "Pueblo del Norte" --server ws://192.168.1.100:8765/ws

# PC 3  
python client.py --name "Nómadas del Este" --server ws://192.168.1.100:8765/ws
```

---

## 7. Ver informes del Observador

Los informes se guardan automáticamente en `genesis/reports/`:

```
reports/
├── period_001.json    # Primer análisis
├── period_002.json    # Segundo análisis
├── individual_analysis_Maria_Lopez.json
├── event_analysis_sequia.json
└── prediction_verification_005.json
```

También disponibles por API:
```
GET http://localhost:8765/observer/latest     # Último informe
GET http://localhost:8765/observer/reports    # Todos los informes  
GET http://localhost:8765/observer/predictions  # Predicciones activas
```

---

## 8. Inspeccionar un individuo

### Por API:
```
GET http://localhost:8765/individuals/{id}
GET http://localhost:8765/individuals/{id}/analysis   # Análisis del Observador
```

### Desde el cliente (futuro UI):
El dashboard web permitirá hacer click en cualquier individuo para ver:
- Todos sus ~200 atributos
- Historial de acciones y decisiones
- Memorias y opiniones sobre otros
- Análisis psicológico del Observador
- Predicción de trayectoria

---

## 9. Rendimiento esperado en Windows

### Servidor (4090 — 24GB):
- Dios (gemma4:31b): ~5-10 seg por decisión, cada 30 ticks
- Observador (gemma4:26b): ~3-8 seg por análisis, cada 60 ticks
- NO se ejecutan simultáneamente — se turnan

### Cliente (3090 — 24GB):
- gemma4:26b: ~2-5 seg por decisión de individuo
- Batch de 5 individuos por tick → 10-25 seg por tick
- Con 50 individuos, cada uno "piensa" cada ~10 ticks

### Cliente (3060/3070 — 8-12GB):
- gemma4:e4b: ~1-3 seg por decisión
- Más rápido pero menos profundo en las decisiones

---

## 10. Dejar corriendo 24/7 en Windows

### Opción 1: Pantalla abierta
Simplemente dejar la terminal de PowerShell abierta.
Desactivar suspensión: Configuración → Sistema → Energía → Nunca.

### Opción 2: Como servicio (más robusto)
Instalar NSSM (Non-Sucking Service Manager):
```powershell
# Descargar nssm de https://nssm.cc/download
nssm install GenesisServer "C:\Python311\python.exe" "C:\genesis\server\server.py"
nssm start GenesisServer
```

### Opción 3: Task Scheduler
Crear tarea programada que ejecute `server.py` al iniciar Windows,
con "Restart on failure" habilitado.

---

## Solución de problemas comunes

### "CUDA out of memory"
- Solo un modelo corre a la vez en el servidor (Dios y Observador se turnan)
- Si persiste, usar gemma4:26b para el Dios también

### "Connection refused" desde otro PC
- Verificar firewall: `netsh advfirewall firewall show rule name="GENESIS Server"`
- Verificar IP correcta: `ipconfig`
- Verificar que Ollama corre: `curl http://localhost:11434/api/tags`

### "El LLM responde lento"
- Verificar que usa GPU: en Ollama, buscar "using CUDA" en los logs
- Reducir `num_ctx` si se queda sin VRAM
- Usar gemma4:e4b en clientes con poca VRAM

### "El JSON del LLM viene mal formado"
- Normal — el sistema tiene fallback automático
- Si es frecuente, aumentar `num_predict` en la config
- Gemma 4 con `format: "json"` en Ollama fuerza output JSON válido
