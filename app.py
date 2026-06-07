from flask import Flask, render_template, jsonify, request
import threading

from use_cases.ScanNetworkUseCase import NetworkScanner

app = Flask(__name__)

# Global variable to store active scan state
scan_state = {
    "status": "idle",  # idle, scanning, completed, failed
    "message": "Listo para iniciar escaneo",
    "progress": 0,
    "results": [],
}

state_lock = threading.Lock()


def bg_scan_task():
    global scan_state

    def update_progress(message, progress):
        with state_lock:
            scan_state["message"] = message
            scan_state["progress"] = progress

    try:
        scanner = NetworkScanner()
        results = scanner.scan_network_full(progress_callback=update_progress)
        with state_lock:
            scan_state["results"] = results
            scan_state["status"] = "completed"
            scan_state["progress"] = 100
            scan_state["message"] = (
                f"Escaneo finalizado. {len(results)} dispositivos encontrados."
            )
    except Exception as e:
        with state_lock:
            scan_state["status"] = "failed"
            scan_state["progress"] = 0
            scan_state["message"] = f"Error durante el escaneo: {str(e)}"
            scan_state["results"] = []


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/scan", methods=["POST"])
def start_scan():
    global scan_state
    with state_lock:
        if scan_state["status"] == "scanning":
            return jsonify(
                {"status": "error", "message": "Ya hay un escaneo en curso"}
            ), 400

        # Reset state and start background scan
        scan_state["status"] = "scanning"
        scan_state["message"] = "Iniciando escáner de red..."
        scan_state["progress"] = 0
        scan_state["results"] = []

    thread = threading.Thread(target=bg_scan_task)
    thread.daemon = True
    thread.start()

    return jsonify(
        {"status": "success", "message": "Escaneo iniciado en segundo plano"}
    )


@app.route("/api/status", methods=["GET"])
def get_status():
    with state_lock:
        return jsonify(scan_state)


@app.route("/api/config", methods=["GET", "POST"])
def handle_config():
    if request.method == "GET":
        scanner = NetworkScanner()
        return jsonify(scanner.load_config())
    else:
        try:
            new_config = request.json
            if not isinstance(new_config, dict):
                return jsonify(
                    {"status": "error", "message": "Configuración inválida"}
                ), 400

            # Basic validation
            authorized_ports = new_config.get("authorized_ports", [])
            common_ports = new_config.get("common_ports", [])
            scan_timeout = new_config.get("scan_timeout", 0.5)

            # Filter and convert to int
            authorized_ports = [int(p) for p in authorized_ports if str(p).isdigit()]
            common_ports = [int(p) for p in common_ports if str(p).isdigit()]
            scan_timeout = float(scan_timeout)

            updated_config = {
                "authorized_ports": authorized_ports,
                "common_ports": common_ports,
                "scan_timeout": scan_timeout,
            }
            scanner = NetworkScanner()
            if scanner.save_config(updated_config):
                return jsonify(
                    {
                        "status": "success",
                        "message": "Configuración guardada correctamente",
                        "config": updated_config,
                    }
                )
            else:
                return jsonify(
                    {
                        "status": "error",
                        "message": "No se pudo escribir el archivo de configuración",
                    }
                ), 500
        except Exception as e:
            return jsonify(
                {
                    "status": "error",
                    "message": f"Error al procesar configuración: {str(e)}",
                }
            ), 400


if __name__ == "__main__":
    # Flask application runs on http://127.0.0.1:5000 by default
    print("Iniciando servidor web del escáner en http://127.0.0.1:5000")
    app.run(debug=True, host="127.0.0.1", port=5000)
