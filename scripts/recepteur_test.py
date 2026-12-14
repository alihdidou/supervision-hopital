#!/usr/bin/env python3
"""Récepteur de test : affiche les notifications envoyées par Alertmanager."""

import json
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = 5001


class Recepteur(BaseHTTPRequestHandler):
    def do_POST(self):
        longueur = int(self.headers.get("Content-Length", 0))
        message = json.loads(self.rfile.read(longueur))
        heure = datetime.now().strftime("%H:%M:%S")
        destinataire = self.path.strip("/")

        for alerte in message.get("alerts", []):
            etiquettes = alerte["labels"]
            print(
                f"{heure} [{destinataire}] {alerte['status'].upper()} "
                f"{etiquettes.get('alertname')} ({etiquettes.get('severity')}) "
                f"- {alerte['annotations'].get('summary', '')}",
                flush=True,
            )

        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass  # masque les journaux HTTP par défaut


if __name__ == "__main__":
    print(f"Récepteur de test à l'écoute sur le port {PORT} (Ctrl + C pour arrêter)")
    HTTPServer(("0.0.0.0", PORT), Recepteur).serve_forever()
