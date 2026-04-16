"""
GENESIS Server — Configuración de producción para multijugador masivo.

Escucha en puertos configurables. Soporta miles de clientes simultáneos.
Incluye rate limiting, autenticación básica, y monitoreo.

Uso:
    python run_server.py --port 8765 --public
    python run_server.py --port 8765 --host 0.0.0.0 --max-clients 1000
"""

import asyncio
import argparse
import sys
import os
import json
import time
import logging
from pathlib import Path

# Agregar paths
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("genesis_server.log", encoding="utf-8"),
    ]
)
logger = logging.getLogger("genesis")


BANNER = r"""
   ╔═══════════════════════════════════════════════════════════════╗
   ║                                                               ║
   ║    ██████  ███████ ███    ██ ███████ ███████ ██ ███████       ║
   ║   ██       ██      ████   ██ ██      ██      ██ ██            ║
   ║   ██   ███ █████   ██ ██  ██ █████   ███████ ██ ███████       ║
   ║   ██    ██ ██      ██  ██ ██ ██           ██ ██      ██       ║
   ║    ██████  ███████ ██   ████ ███████ ███████ ██ ███████       ║
   ║                                                               ║
   ║   Un mundo donde la IA cree que existe.                       ║
   ║   Powered by Gemma 4 · Ollama · FastAPI                      ║
   ╚═══════════════════════════════════════════════════════════════╝
"""


def get_local_ip():
    """Obtiene la IP local para mostrar a los jugadores."""
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def get_public_ip():
    """Obtiene la IP publica si hay salida a internet."""
    import urllib.request
    services = [
        "https://api.ipify.org",
        "https://ifconfig.me/ip",
        "https://checkip.amazonaws.com",
    ]
    for url in services:
        try:
            with urllib.request.urlopen(url, timeout=5) as req:
                ip = req.read().decode("utf-8").strip()
                if ip and len(ip) < 80:
                    return ip
        except Exception:
            continue
    return ""


def check_ollama():
    """Verifica que Ollama esté corriendo."""
    import urllib.request
    try:
        req = urllib.request.urlopen("http://localhost:11434/api/tags", timeout=5)
        data = json.loads(req.read())
        models = [m["name"] for m in data.get("models", [])]
        return True, models
    except Exception as e:
        return False, str(e)


def check_port(port):
    """Verifica que el puerto esté libre."""
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("localhost", port)) != 0


def _database_paths(db_path):
    db_file = Path(db_path).expanduser()
    if not db_file.is_absolute():
        db_file = Path.cwd() / db_file
    db_file = db_file.resolve(strict=False)
    return [
        db_file,
        Path(str(db_file) + "-wal"),
        Path(str(db_file) + "-shm"),
        Path(str(db_file) + "-journal"),
    ]


def _delete_database_files(db_path):
    removed = []
    for path in _database_paths(db_path):
        if not path.exists():
            continue
        if path.is_dir():
            raise IsADirectoryError(f"No se borra una carpeta como base de datos: {path}")
        path.unlink()
        removed.append(path)
    return removed


def maybe_reset_database(db_path, reset=False, keep=False):
    """Ask whether an existing SQLite world should be deleted before startup."""
    db_file = _database_paths(db_path)[0]
    existing = [path for path in _database_paths(db_path) if path.exists()]

    if keep:
        print(f"  Base de datos: {db_file} (conservada)")
        return False

    if not existing:
        print(f"  Base de datos: {db_file} (se creara nueva)")
        return False

    print()
    print(f"  Base de datos anterior detectada: {db_file}")
    if len(existing) > 1:
        print("  Tambien hay archivos auxiliares de SQLite.")

    should_delete = reset
    if not reset:
        try:
            answer = input("  Borrar base de datos anterior y empezar mundo nuevo? (s/N): ")
        except EOFError:
            answer = ""
        answer = answer.strip().lower().replace("\u00ed", "i")
        should_delete = answer in {"s", "si", "y", "yes"}

    if not should_delete:
        print("  Conservando base de datos anterior.")
        return False

    removed = _delete_database_files(db_path)
    print(f"  Base de datos anterior borrada ({len(removed)} archivo(s)).")
    return True


def main():
    parser = argparse.ArgumentParser(description="GENESIS World Server")
    parser.add_argument("--host", default="0.0.0.0", help="Host (0.0.0.0 para público)")
    parser.add_argument("--port", type=int, default=8765, help="Puerto del servidor")
    parser.add_argument("--max-clients", type=int, default=500, help="Máximo de clientes")
    parser.add_argument("--engine", default="auto", choices=["lmstudio", "ollama", "auto"], help="Motor LLM")
    parser.add_argument("--god-model", default="", help="Modelo para el Dios (vacío=auto)")
    parser.add_argument("--observer-model", default="", help="Modelo para el Observador (vacío=mismo que Dios)")
    parser.add_argument("--tick-interval", type=float, default=2.0, help="Segundos entre ticks")
    parser.add_argument("--god-interval", type=int, default=60, help="Ticks entre consultas al Dios")
    parser.add_argument("--public", action="store_true", help="Modo público")
    parser.add_argument("--public-ip", default="", help="IP publica manual si la autodeteccion falla")
    parser.add_argument("--no-browser", action="store_true", help="No abrir el navegador al iniciar")
    parser.add_argument("--no-god", action="store_true", help="Correr sin Dios")
    parser.add_argument("--db", default="world.db", help="Ruta de la base de datos")
    parser.add_argument("--reset-db", action="store_true", help="Borrar la base de datos al iniciar sin preguntar")
    parser.add_argument("--keep-db", action="store_true", help="Conservar la base de datos al iniciar sin preguntar")
    args = parser.parse_args()
    if args.reset_db and args.keep_db:
        parser.error("--reset-db y --keep-db no pueden usarse juntos")

    print(BANNER)

    # ── Verificaciones ────────────────────────────────────
    local_ip = get_local_ip()
    public_ip = args.public_ip or get_public_ip()
    local_http_url = f"http://{local_ip}:{args.port}"
    local_ws_url = f"ws://{local_ip}:{args.port}/ws"
    public_http_url = f"http://{public_ip}:{args.port}" if public_ip else local_http_url
    public_ws_url = f"ws://{public_ip}:{args.port}/ws" if public_ip else local_ws_url
    print(f"  📡 IP Local: {local_ip}")
    print(f"  🌎 IP Publica: {public_ip or '(no detectada)'}")
    print(f"  🔌 Puerto: {args.port}")
    print(f"  🌐 Modo: {'PÚBLICO' if args.public or args.host == '0.0.0.0' else 'LOCAL'}")
    print(f"  👥 Máx. clientes: {args.max_clients}")
    print()

    # Check puerto
    if not check_port(args.port):
        print(f"  ❌ El puerto {args.port} ya está en uso.")
        print(f"     Prueba: python run_server.py --port {args.port + 1}")
        sys.exit(1)
    print(f"  ✅ Puerto {args.port} disponible")

    # Check motor LLM
    if not args.no_god:
        if args.engine == "auto":
            print("  Detectando motor LLM...")
            # Probar LM Studio primero
            try:
                import urllib.request
                req = urllib.request.urlopen("http://localhost:1234/v1/models", timeout=5)
                data = json.loads(req.read())
                models = [m["id"] for m in data.get("data", [])]
                if models:
                    args.engine = "lmstudio"
                    if not args.god_model:
                        args.god_model = models[0]
                    print(f"  [OK] LM Studio detectado: {models[0]}")
            except Exception:
                pass

            if args.engine == "auto":
                ok, info = check_ollama()
                if ok:
                    args.engine = "ollama"
                    if not args.god_model:
                        gemma = [m for m in info if "gemma4" in m]
                        args.god_model = gemma[0] if gemma else (info[0] if info else "gemma4:26b")
                    print(f"  [OK] Ollama detectado: {args.god_model}")
                else:
                    print(f"  [!] No se detecto LM Studio ni Ollama.")
                    print(f"      Abre LM Studio con un modelo cargado, o inicia Ollama.")
                    args.no_god = True
        elif args.engine == "lmstudio":
            try:
                import urllib.request
                req = urllib.request.urlopen("http://localhost:1234/v1/models", timeout=5)
                data = json.loads(req.read())
                models = [m["id"] for m in data.get("data", [])]
                print(f"  [OK] LM Studio: {models}")
                if not args.god_model and models:
                    args.god_model = models[0]
            except Exception:
                print(f"  [!] LM Studio no responde en localhost:1234")
                print(f"      Abre LM Studio y haz click en Start Server")
                args.no_god = True
        elif args.engine == "ollama":
            ok, info = check_ollama()
            if ok:
                print(f"  [OK] Ollama: {info}")
            else:
                print(f"  [!] Ollama no disponible")
                args.no_god = True

        if not args.observer_model:
            args.observer_model = args.god_model
    else:
        print("  Modo sin Dios (--no-god)")
        args.engine = "none"

    maybe_reset_database(args.db, reset=args.reset_db, keep=args.keep_db)

    print()
    print(f"  ═══════════════════════════════════════════════")
    print(f"  🎮 Los jugadores deben conectarse a:")
    print(f"  ")
    print(f"     Publico:  {public_ws_url}")
    print(f"     LAN:      {local_ws_url}")
    print(f"     Local:    ws://localhost:{args.port}/ws")
    print(f"     Portal:   {public_http_url}")
    print(f"     Dashboard:{public_http_url}/dashboard")
    print(f"     Cliente:  {public_http_url}/download/client.zip")
    print(f"  ═══════════════════════════════════════════════")
    print()

    # ── Configurar y arrancar ─────────────────────────────
    # Importar server después de las verificaciones
    from server import Config, app, server as genesis_server
    import uvicorn

    Config.HOST = args.host
    Config.PORT = args.port
    Config.ENGINE = "lmstudio" if args.engine == "none" else args.engine
    Config.GOD_MODEL = "" if Config.ENGINE == "lmstudio" else args.god_model
    Config.OBSERVER_MODEL = "" if Config.ENGINE == "lmstudio" else args.observer_model
    Config.OLLAMA_URL = "http://localhost:11434" if Config.ENGINE == "ollama" else "http://localhost:1234"
    Config.TICK_INTERVAL = args.tick_interval
    Config.GOD_INTERVAL = args.god_interval
    Config.DB_PATH = args.db
    Config.MAX_CLIENTS = args.max_clients
    Config.ENABLE_LLM = not args.no_god
    Config.LOCAL_IP = local_ip
    Config.PUBLIC_IP = public_ip
    Config.LOCAL_HTTP_URL = local_http_url
    Config.LOCAL_WS_URL = local_ws_url
    Config.PUBLIC_HTTP_URL = public_http_url
    Config.PUBLIC_WS_URL = public_ws_url

    print("  ▶ Iniciando mundo...\n")

    if not args.no_browser:
        import threading
        import webbrowser

        def open_portal():
            time.sleep(1.5)
            webbrowser.open(public_http_url)

        threading.Thread(target=open_portal, daemon=True).start()

    uvicorn.run(
        app,
        host=args.host,
        port=args.port,
        log_level="info",
        ws_max_size=16 * 1024 * 1024,
        ws_ping_interval=30,
        ws_ping_timeout=300,
        timeout_keep_alive=300,
    )


if __name__ == "__main__":
    main()
