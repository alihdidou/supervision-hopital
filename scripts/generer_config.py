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
TYPES_ACCEPTES = ("serveur",)
PORT_NODE_EXPORTER = 9100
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

        if cible["type"] not in TYPES_ACCEPTES:
            raise ErreurInventaire(
                f"cible « {nom} » : type « {cible['type']} » inconnu "
                f"(acceptés : {', '.join(TYPES_ACCEPTES)})"
            )

        if cible["type"] == "serveur" and ":" in str(cible["adresse"]):
            raise ErreurInventaire(
                f"cible « {nom} » : adresse sans port attendue ({PORT_NODE_EXPORTER} est ajouté)"
            )


def groupe_serveur(cible):
    """Un serveur = un groupe, pour porter ses propres étiquettes."""
    return {
        "targets": [f"{cible['adresse']}:{PORT_NODE_EXPORTER}"],
        "labels": {
            "nom": str(cible["nom"]),
            "responsable": str(cible["responsable"]),
        },
    }


def construire_config(cibles):
    """Construit le dictionnaire de configuration Prometheus."""
    serveurs = [c for c in cibles if c["type"] == "serveur"]
    return {
        "global": {"scrape_interval": INTERVALLE_COLLECTE},
        "scrape_configs": [
            {
                "job_name": "prometheus",
                "static_configs": [{"targets": ["localhost:9090"]}],
            },
            {
                "job_name": "serveurs",
                "static_configs": [groupe_serveur(c) for c in serveurs],
            },
        ],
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
