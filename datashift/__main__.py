"""Start the game: python -m datashift"""
import argparse
import socket
import threading
import webbrowser


def _already_running(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m datashift", description="Start Data Shift.")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true", help="don't open a browser tab")
    args = parser.parse_args()

    try:
        import uvicorn
        from .server import app
    except ImportError as exc:
        print(f"\n  Missing package: {exc.name}. Install the game's requirements first:\n"
              "    python -m pip install -r requirements.txt\n")
        raise SystemExit(1)

    url = f"http://127.0.0.1:{args.port}"
    if _already_running(args.port):
        # A second double-click shouldn't fail: the game is already up, so just show it.
        print(f"\n  Data Shift is already running at {url}. Opening it.\n")
        if not args.no_browser:
            webbrowser.open(url)
        return
    print(f"\n  Data Shift is running at {url}\n  Close this window (or press Ctrl+C) to stop it.\n")
    if not args.no_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    # Bound to 127.0.0.1 only: the checker reads your files and database, so it must not be reachable from the network.
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
