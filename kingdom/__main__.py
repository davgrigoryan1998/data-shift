"""Start the game: python -m kingdom"""
import argparse
import threading
import webbrowser


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m kingdom", description="Open the gates of Vael.")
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
    print(f"\n  The gates of Vael open at {url}\n  Press Ctrl+C to leave the kingdom.\n")
    if not args.no_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    # Bound to 127.0.0.1 only: the checker reads your files and database, so it must not be reachable from the network.
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
