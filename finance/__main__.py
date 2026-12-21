import webbrowser
from threading import Thread

from werkzeug.serving import make_server

from . import create_app


def main():
    app = create_app()
    # Свободный порт позволит запустить приложение, если порт 5000 занят.
    server = make_server("127.0.0.1", 0, app, threaded=True)
    address = f"http://127.0.0.1:{server.server_port}/"
    print(f"Open in your browser: {address}", flush=True)
    print("Press Ctrl+C or close this window to stop.", flush=True)
    browser = Thread(target=webbrowser.open, args=(address,), daemon=True)
    browser.start()
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
