"""
GENESIS Client — Launcher fácil de distribuir.

Cualquier persona con Python + Ollama + GPU puede:
1. Descargar este archivo
2. Ejecutar: python join_world.py --server ws://IP:8765/ws
3. Jugar

El launcher se encarga de verificar dependencias, descargar modelos
y conectar al mundo automáticamente.
"""

import subprocess
import sys
import os
import json
import argparse
import asyncio
import platform


BANNER = r"""
   ╔═══════════════════════════════════════════════╗
   ║     🌍 GENESIS — Únete al Mundo 🌍            ║
   ║                                               ║
   ║     Tu civilización te espera.                ║
   ╚═══════════════════════════════════════════════╝
"""

REQUIRED_PACKAGES = ["websockets", "aiohttp", "aiosqlite", "rich"]
DEFAULT_MODEL = "gemma4:26b"


def check_python():
    v = sys.version_info
    if v.major < 3 or (v.major == 3 and v.minor < 10):
        print(f"❌ Python 3.10+ requerido. Tienes {v.major}.{v.minor}")
        print("   Descarga: https://python.org")
        return False
    print(f"✅ Python {v.major}.{v.minor}.{v.micro}")
    return True


def check_gpu():
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            gpu_info = result.stdout.strip()
            print(f"✅ GPU: {gpu_info}")
            return True
    except Exception:
        pass
    print("⚠️  No se detectó GPU NVIDIA. Ollama usará CPU (más lento).")
    return True  # Continuar de todas formas


def check_ollama():
    try:
        import urllib.request
        req = urllib.request.urlopen("http://localhost:11434/api/tags", timeout=5)
        data = json.loads(req.read())
        models = [m["name"] for m in data.get("models", [])]
        print(f"✅ Ollama corriendo. Modelos: {models}")
        return True, models
    except Exception:
        print("❌ Ollama no está corriendo.")
        print("   1. Descarga: https://ollama.com/download")
        if platform.system() == "Windows":
            print("   2. Ejecuta el instalador de Windows")
            print("   3. Ollama se inicia automáticamente")
        else:
            print("   2. Ejecuta: curl -fsSL https://ollama.com/install.sh | sh")
            print("   3. Ejecuta: ollama serve")
        return False, []


def install_packages():
    """Instala paquetes necesarios automáticamente."""
    missing = []
    for pkg in REQUIRED_PACKAGES:
        try:
            __import__(pkg)
        except ImportError:
            missing.append(pkg)

    if missing:
        print(f"📦 Instalando: {', '.join(missing)}...")
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", *missing, "--quiet"
        ])
        print("✅ Dependencias instaladas")
    else:
        print("✅ Dependencias OK")


def pull_model(model):
    """Descarga el modelo de Ollama si no está."""
    try:
        import urllib.request
        req = urllib.request.urlopen("http://localhost:11434/api/tags", timeout=5)
        data = json.loads(req.read())
        models = [m["name"] for m in data.get("models", [])]

        # Check si ya está (con o sin tag)
        model_base = model.split(":")[0]
        if any(model_base in m for m in models):
            print(f"✅ Modelo {model} disponible")
            return True

        print(f"📥 Descargando {model}... (esto puede tardar varios minutos)")
        subprocess.run(["ollama", "pull", model], check=True)
        print(f"✅ Modelo {model} descargado")
        return True

    except Exception as e:
        print(f"❌ Error descargando modelo: {e}")
        return False


def test_server_connection(server_url):
    """Verifica que el servidor esté accesible."""
    import urllib.request
    # Convertir ws:// a http://
    http_url = server_url.replace("ws://", "http://").replace("/ws", "/status")
    try:
        req = urllib.request.urlopen(http_url, timeout=10)
        data = json.loads(req.read())
        print(f"✅ Servidor accesible:")
        print(f"   Tick: {data.get('tick', '?')}")
        print(f"   Fecha: {data.get('date', '?')}")
        print(f"   Clientes: {data.get('clients', '?')}")
        print(f"   Individuos: {data.get('total_individuals', '?')}")
        return True
    except Exception as e:
        print(f"❌ No se puede conectar al servidor: {e}")
        print(f"   URL: {http_url}")
        print(f"   ¿El servidor está corriendo? ¿La IP es correcta?")
        return False


def choose_civilization_type():
    """Pregunta al jugador qué tipo de civilización quiere."""
    print()
    print("  ¿Qué tipo de civilización quieres crear?")
    print()
    print("  [1] 🧑 Humana — Individuos con emociones, idioma, cultura, mortalidad")
    print("  [2] 🤖 Robot IA — Entidades sintéticas conscientes, lógicas, sin hambre")
    print("  [3] 🔀 Mixta — Combinación de humanos y robots")
    print()

    while True:
        choice = input("  Elige (1/2/3): ").strip()
        if choice in ("1", "2", "3"):
            return ["human", "robot", "mixed"][int(choice) - 1]
        print("  Opción no válida.")

def choose_community_mode():
    """Permite elegir poblacion inicial automatica o definida por el jugador."""
    print()
    print("  Como quieres crear la comunidad?")
    print()
    print("  [1] Por defecto - GENESIS genera hasta 5 individuos automaticamente")
    print("  [2] Personalizada - eliges 1 a 5 individuos, tipo, nombre y prompt privado")
    print()
    while True:
        choice = input("  Elige (1/2): ").strip()
        if choice in ("", "1"):
            return "default"
        if choice == "2":
            return "custom"
        print("  Opcion no valida.")


def _read_custom_count():
    while True:
        raw = input("  Cantidad de individuos personalizados (1-5): ").strip()
        try:
            count = int(raw)
        except ValueError:
            print("  Escribe un numero entre 1 y 5.")
            continue
        if 1 <= count <= 5:
            return count
        print("  Debe ser entre 1 y 5.")


def _read_custom_kind(index):
    print()
    print(f"  Individuo {index}")
    print("  [1] Hombre")
    print("  [2] Mujer")
    print("  [3] Robot")
    while True:
        choice = input("  Tipo (1/2/3): ").strip()
        if choice == "1":
            return "human", "male"
        if choice == "2":
            return "human", "female"
        if choice == "3":
            return "robot", "synthetic"
        print("  Opcion no valida.")


def _read_private_system_prompt():
    print("  Prompt system privado opcional.")
    print("  Enter directo lo deja vacio; para multiples lineas, termina con otra linea vacia.")
    lines = []
    while True:
        prefix = "  > " if not lines else "  | "
        line = input(prefix)
        if not line.strip():
            break
        lines.append(line)
    return "\n".join(lines).strip()


def choose_custom_founders():
    """Recolecta especificaciones privadas para la comunidad personalizada."""
    print()
    print("  Comunidad personalizada")
    print("  El prompt system queda solo en este cliente y se usa como system prompt")
    print("  cuando ese individuo piensa, decide o interactua.")
    count = _read_custom_count()
    founders = []
    used_names = set()
    for i in range(1, count + 1):
        entity_type, sex = _read_custom_kind(i)
        while True:
            name = input("  Nombre: ").strip()
            if not name:
                name = f"Individuo {i}"
            key = name.lower()
            if key not in used_names:
                used_names.add(key)
                break
            print("  Ese nombre ya esta usado en esta comunidad.")
        system_prompt = _read_private_system_prompt()
        founders.append({
            "entity_type": entity_type,
            "sex": sex,
            "name": name,
            "custom_system_prompt": system_prompt,
        })
    return founders


def main():
    parser = argparse.ArgumentParser(description="GENESIS — Únete al mundo")
    parser.add_argument("--server", required=True, help="URL del servidor (ws://IP:PUERTO/ws)")
    parser.add_argument("--name", help="Nombre de tu civilización")
    parser.add_argument("--type", choices=["human", "robot", "mixed"], help="Tipo de civilización")
    parser.add_argument("--community-mode", choices=["default", "custom"], help="Modo de comunidad inicial")
    parser.add_argument("--custom-founders-json", help="JSON con individuos personalizados")
    parser.add_argument("--model", default="", help="Modelo a usar (vacío = auto)")
    parser.add_argument("--engine", default="auto", choices=["lmstudio", "ollama", "auto"], help="Motor LLM")
    parser.add_argument("--population", type=int, default=5, help="Población inicial por defecto (1-5)")
    parser.add_argument("--skip-checks", action="store_true", help="Saltar verificaciones")
    parser.add_argument("--no-browser", action="store_true", help="No abrir el dashboard al terminar la generacion")
    args = parser.parse_args()

    print(BANNER)

    if not args.skip_checks:
        print("  Verificando sistema...\n")

        if not check_python():
            sys.exit(1)

        check_gpu()
        install_packages()

        # Verificar LM Studio
        try:
            import urllib.request
            req = urllib.request.urlopen("http://localhost:1234/v1/models", timeout=5)
            data = json.loads(req.read())
            models = [m["id"] for m in data.get("data", [])]
            print(f"  [OK] LM Studio activo: {models[0] if models else '(sin modelo)'}")
        except Exception:
            print("  [X] LM Studio no responde en localhost:1234")
            print("      Abre LM Studio > Carga modelo > Developer > Start Server")
            sys.exit(1)

        print()

        if not test_server_connection(args.server):
            sys.exit(1)

    # Agregar paths
    script_dir = os.path.dirname(os.path.abspath(__file__))
    parent_dir = os.path.dirname(script_dir)
    sys.path.insert(0, script_dir)
    sys.path.insert(0, parent_dir)
    args.engine = "lmstudio"

    # Nombre de civilización
    if not args.name:
        print()
        args.name = input("  Nombre de tu civilización: ").strip()
        if not args.name:
            args.name = f"Civilización-{os.getpid()}"

    if not args.community_mode:
        args.community_mode = choose_community_mode()

    custom_founders = []
    if args.community_mode == "custom":
        args.type = "mixed"
        if args.custom_founders_json:
            raw = args.custom_founders_json
            if os.path.exists(raw):
                with open(raw, "r", encoding="utf-8") as fh:
                    custom_founders = json.load(fh)
            else:
                custom_founders = json.loads(raw)
        else:
            custom_founders = choose_custom_founders()
        args.population = max(1, min(5, len(custom_founders)))
    elif not args.type:
        args.type = choose_civilization_type()

    print()
    print(f"  ===================================")
    print(f"  {args.name}")
    print(f"  Servidor: {args.server}")
    print(f"  Comunidad: {args.community_mode}")
    print(f"  Tipo: {args.type}")
    print(f"  Motor: {args.engine}")
    print(f"  Modelo: {args.model or '(el cargado en LM Studio)'}")
    print(f"  Poblacion: {args.population}")
    print(f"  ===================================")
    print()

    confirm = input("  Iniciar? (s/n): ").strip().lower()
    if confirm not in ("s", "si", "sí", "y", "yes", ""):
        print("  Cancelado.")
        sys.exit(0)

    print("\n  Conectando al mundo...\n")

    from client import GenesisClient, ClientConfig

    ClientConfig.MODEL = ""
    ClientConfig.ENGINE = "lmstudio"
    ClientConfig.OLLAMA_URL = "http://localhost:1234"
    ClientConfig.INITIAL_POPULATION = args.population
    ClientConfig.OPEN_DASHBOARD_AFTER_GENERATION = not args.no_browser

    async def run():
        client = GenesisClient(name=args.name, server_url=args.server)
        client.civ_type = args.type
        client.community_mode = args.community_mode
        client.custom_founders = custom_founders
        await client.connect()
        await client.generate_initial_population()
        await client.run()

    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        print("\n\n  👋 Desconectado del mundo. Tu civilización persiste en el servidor.")
    except Exception as e:
        print(f"\n  ❌ Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
