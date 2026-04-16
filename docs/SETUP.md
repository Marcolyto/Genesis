# GENESIS — Guía de Instalación

## Requisitos

### Servidor (RTX 4090 — 24GB VRAM)
- Ubuntu 22.04+ o Windows con WSL2
- Ollama instalado
- Python 3.10+
- 32GB+ RAM recomendado

### Cliente (RTX 3090 o similar — 24GB VRAM)
- Ollama instalado  
- Python 3.10+
- 16GB+ RAM

---

## 1. Instalar Ollama

```bash
curl -fsSL https://ollama.com/install.sh | sh
```

### Servidor: descargar modelo grande (Dios)
```bash
ollama pull llama3.1:70b-instruct-q4_K_M
# Alternativa si no cabe: llama3.1:8b-instruct (menos "inteligente" como Dios)
```

### Cliente: descargar modelo pequeño (individuos)
```bash
ollama pull llama3.1:8b-instruct-q4_K_M
```

---

## 2. Instalar dependencias Python

```bash
pip install fastapi uvicorn websockets ollama aiosqlite rich --break-system-packages
```

---

## 3. Iniciar el servidor

En la máquina con RTX 4090:

```bash
cd genesis/server
python server.py
```

El servidor arranca en `0.0.0.0:8765`.
Verás en el log:
```
🌍 Mundo GENESIS inicializado
✝ Dios inicializado con modelo llama3.1:70b-instruct-q4_K_M
▶ Loop del mundo iniciado
```

### Verificar que funciona:
```bash
curl http://localhost:8765/status
```

---

## 4. Conectar un cliente

En cada PC con GPU:

```bash
cd genesis/client
python client.py \
    --name "Mi Civilización" \
    --server ws://IP_DEL_SERVIDOR:8765/ws \
    --model llama3.1:8b-instruct-q4_K_M
```

Reemplaza `IP_DEL_SERVIDOR` con la IP local del servidor (ej: `192.168.1.100`).

El cliente:
1. Se conecta al servidor
2. Genera 10 individuos iniciales con el LLM (tarda unos minutos)
3. Empieza a simular decisiones autónomas

---

## 5. Múltiples clientes

Cada PC adicional ejecuta su propio cliente:

```bash
# PC 2
python client.py --name "Los Nórdicos" --server ws://192.168.1.100:8765/ws

# PC 3
python client.py --name "Pueblo del Río" --server ws://192.168.1.100:8765/ws
```

Cada civilización aparece en una zona distinta del mundo y evoluciona independientemente
hasta que sus individuos se encuentran geográficamente.

---

## 6. Monitorear el mundo

### API REST del servidor:
- `GET /status` — estado general del mundo
- `GET /individuals/{id}` — datos completos de un individuo

### Logs del servidor:
```
📊 Tick 150 | Año 1, Día 15, primavera | 3 clientes | 30 individuos | 1 eventos activos
✝ Dios observó: "La tensión entre las civilizaciones del norte y sur..."
   ⚡ Intervención: Sequía prolongada (severidad 0.6)
👶 Nació: Amara Osei — twi, agricultora
```

---

## Arquitectura de red

```
Puerto 8765/TCP: WebSocket para clientes
Puerto 8765/HTTP: API REST para monitoreo

Firewall: abrir puerto 8765 en el servidor
```

---

## Modelos recomendados por GPU

| GPU          | VRAM  | Modelo recomendado                | Rol        |
|-------------|-------|-----------------------------------|------------|
| RTX 4090    | 24GB  | llama3.1:70b-instruct-q4_K_M     | Servidor   |
| RTX 3090    | 24GB  | llama3.1:8b-instruct + extras     | Cliente    |
| RTX 3080    | 10GB  | llama3.2:3b-instruct              | Cliente    |
| RTX 3070    | 8GB   | phi3:mini                         | Cliente    |
| RTX 3060    | 12GB  | llama3.1:8b-instruct-q4_K_M      | Cliente    |

---

## Tips de rendimiento

- **Batch processing**: El cliente procesa 5 individuos por tick. 
  Ajusta `DECISION_BATCH_SIZE` según tu GPU.
- **No todos piensan cada tick**: Solo un subset aleatorio decide por ciclo.
- **Persistencia**: El servidor guarda en SQLite automáticamente.
  Si se cae, el mundo se recupera al reiniciar.
- **Temperatura del LLM**: 0.85-0.9 para decisiones diversas y realistas.
