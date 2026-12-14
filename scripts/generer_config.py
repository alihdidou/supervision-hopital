#!/usr/bin/env python3
"""Génère prometheus/prometheus.yml à partir de l'inventaire (FR1).

Usage :
    python3 scripts/generer_config.py
    python3 scripts/generer_config.py --inventaire FICHIER --sortie FICHIER
"""

import argparse
import sys
from pathlib import Path

import yaml

CHAMPS_OBLIGATOIRES = ("nom", "adresse", "type", "responsable")
TYPES_ACCEPTES = ("serveur", "service-http", "service-tcp", "reseau")
PORT_NODE_EXPORTER = 9100
BLACKBOX = "blackbox-exporter:9115"
SNMP = "snmp-exporter:9116"
INTERVALLE_COLLECTE = "15s"  # NFR1
ENTETE = "# Fichier généré par scripts/generer_config.py : ne pas modifier à la main.\n"


class ErreurInventaire(Exception):
    """Inventaire invalide ; le message nomme la cible fautive."""


def charger_inventaire(chemin):
    """Lit le fichier YAML et renvoie la liste des cibles."""
    with open(chemin, encoding="utf-8") as fichier:
        donnees = yaml.safe_load(fichier)
    if not isinstance(donnees, dict) or not donnees.get("cibles"):
        raise ErreurInventaire("aucune cible trouvée sous la clé « cibles »")
    return donnees["cibles"]


def valider(cibles):
    """Vérifie chaque cible ; lève ErreurInventaire à la première erreur."""
    noms_vus = set()
    for numero, cible in enumerate(cibles, start=1):
        if not isinstance(cible, dict):
            raise ErreurInventaire(f"cible n°{numero} : format invalide")

        for champ in CHAMPS_OBLIGATOIRES:
            if not cible.get(champ):
                raise ErreurInventaire(f"cible n°{numero} : champ « {champ} » manquant")

        nom = str(cible["nom"])
        if nom in noms_vus:
            raise ErreurInventaire(f"cible « {nom} » : nom en double")
        noms_vus.add(nom)

        type_cible = cible["type"]
        if type_cible not in TYPES_ACCEPTES:
            raise ErreurInventaire(
                f"cible « {nom} » : type « {type_cible} » inconnu "
                f"(acceptés : {', '.join(TYPES_ACCEPTES)})"
            )

        adresse = str(cible["adresse"])
        if type_cible == "serveur" and ":" in adresse:
            raise ErreurInventaire(
                f"cible « {nom} » : adresse sans port attendue ({PORT_NODE_EXPORTER} est ajouté)"
            )
        if type_cible == "reseau" and ":" in adresse:
            raise ErreurInventaire(f"cible « {nom} » : adresse IP attendue, sans port")
        if type_cible == "service-http" and not adresse.startswith(("http://", "https://")):
            raise ErreurInventaire(f"cible « {nom} » : URL commençant par http:// ou https:// attendue")
        if type_cible == "service-tcp":
            hote, _, port = adresse.rpartition(":")
            if not hote or not port.isdigit():
                raise ErreurInventaire(f"cible « {nom} » : format hôte:port attendu")


def groupe(cible, adresse):
    """Une cible = un groupe, pour porter ses propres étiquettes."""
    return {
        "targets": [adresse],
        "labels": {
            "nom": str(cible["nom"]),
            "responsable": str(cible["responsable"]),
        },
    }


def job_sonde(nom_job, chemin, module, cibles, exporteur):
    """Job interrogé à travers un exporteur (Blackbox ou SNMP)."""
    return {
        "job_name": nom_job,
        "metrics_path": chemin,
        "params": {"module": [module]},
        "static_configs": [groupe(c, str(c["adresse"])) for c in cibles],
        "relabel_configs": [
            # 1. L'adresse de l'inventaire devient le paramètre ?target= de la requête.
            {"source_labels": ["__address__"], "target_label": "__param_target"},
            # 2. L'étiquette instance garde l'adresse réelle, pas celle de l'exporteur.
            {"source_labels": ["__param_target"], "target_label": "instance"},
            # 3. Prometheus envoie la requête à l'exporteur.
            {"target_label": "__address__", "replacement": exporteur},
        ],
    }


def construire_config(cibles):
    """Construit le dictionnaire de configuration Prometheus."""
    def du_type(type_cible):
        return [c for c in cibles if c["type"] == type_cible]

    jobs = [{"job_name": "prometheus", "static_configs": [{"targets": ["localhost:9090"]}]}]

    if du_type("serveur"):
        jobs.append({
            "job_name": "serveurs",
            "static_configs": [
                groupe(c, f"{c['adresse']}:{PORT_NODE_EXPORTER}") for c in du_type("serveur")
            ],
        })
    if du_type("service-http"):
        jobs.append(job_sonde("services-http", "/probe", "http_2xx", du_type("service-http"), BLACKBOX))
    if du_type("service-tcp"):
        jobs.append(job_sonde("services-tcp", "/probe", "tcp_connect", du_type("service-tcp"), BLACKBOX))
    if du_type("reseau"):
        jobs.append(job_sonde("reseau", "/snmp", "if_mib", du_type("reseau"), SNMP))

    return {
        "global": {
            "scrape_interval": INTERVALLE_COLLECTE,
            "evaluation_interval": INTERVALLE_COLLECTE,
        },
        "rule_files": ["/etc/prometheus/rules/*.yml"],
        "alerting": {
            "alertmanagers": [{"static_configs": [{"targets": ["alertmanager:9093"]}]}],
        },
        "scrape_configs": jobs,
    }


def ecrire(config, chemin):
    """Écrit la configuration en YAML, précédée de l'en-tête."""
    texte = ENTETE + yaml.safe_dump(config, sort_keys=False, allow_unicode=True)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")


def main():
    parseur = argparse.ArgumentParser(description="Génère la configuration Prometheus.")
    parseur.add_argument("--inventaire", type=Path, default=Path("inventaire/inventaire.yaml"))
    parseur.add_argument("--sortie", type=Path, default=Path("prometheus/prometheus.yml"))
    args = parseur.parse_args()

    try:
        cibles = charger_inventaire(args.inventaire)
        valider(cibles)
    except (OSError, yaml.YAMLError, ErreurInventaire) as erreur:
        print(f"Erreur : {erreur}", file=sys.stderr)
        return 1

    ecrire(construire_config(cibles), args.sortie)
    print(f"{len(cibles)} cible(s) → {args.sortie}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
