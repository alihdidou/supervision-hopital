# Supervision des serveurs et infrastructures hospitalières

Environnement centralisé de supervision : collecte des métriques (CPU, mémoire, disque, réseau), surveillance de la disponibilité des services, tableaux de bord, alertes par e-mail et historique sur 30 jours.

Technologies : Linux, Docker, Python, Prometheus, Grafana, Alertmanager.

## Le serveur

Le projet tourne sur une machine virtuelle :

| Élément | Valeur |
| --- | --- |
| Hyperviseur | VirtualBox |
| Système | Ubuntu Server 26.04 LTS |
| Ressources | 2 processeurs, 4 Go de RAM |
| Réseau | accès par pont : la VM a sa propre adresse sur le réseau local |
| Utilisateur | `supervision` |

Tous les composants tournent dans des conteneurs Docker :

| Composant | Rôle | Port |
| --- | --- | --- |
| Prometheus | collecte et stocke les métriques, évalue les règles d'alerte | 9090 |
| Grafana | affiche les tableaux de bord et l'historique | 3000 |
| Alertmanager | regroupe les alertes et les envoie par e-mail | 9093 |
| Node Exporter | expose les métriques du serveur (CPU, mémoire, disque, réseau) | 9100 |
| Blackbox Exporter | teste la disponibilité des services HTTP et TCP | 9115 |
| SNMP Exporter | interroge les équipements réseau | 9116 |

## Se connecter

### 1. Trouver l'adresse de la VM

Sur la console de la VM :

```bash
ip a
```

L'adresse est sur la ligne `inet` de l'interface `enp0s3`, par exemple `192.168.1.7`. Elle peut changer selon le réseau. Dans la suite, remplace `IP_VM` par cette adresse.

### 2. Se connecter en SSH

Depuis le terminal de ton PC, connecté au même réseau que la VM :

```bash
ssh supervision@IP_VM
```

### 3. Ouvrir Prometheus

Dans le navigateur : `http://IP_VM:9090`

- **Status > Targets** : l'état de chaque cible supervisée (UP ou DOWN).
- **Alerts** : l'état des alertes (inactive, pending, firing).
- **Graph** : pour exécuter une requête PromQL, par exemple `up`.

### 4. Ouvrir Grafana

Dans le navigateur : `http://IP_VM:3000`

- Utilisateur : `admin`
- Mot de passe : celui défini dans le fichier `.env` (variable `GRAFANA_ADMIN_PASSWORD`), qui n'est pas versionné.

Trois tableaux de bord sont disponibles dans **Dashboards** : **Serveurs**, **Services** et **Reseau**.

### 5. Ouvrir Alertmanager

Dans le navigateur : `http://IP_VM:9093`, pour voir les alertes en cours.

## Démarrer le projet

```bash
cd ~/supervision-hopital
cp .env.exemple .env        # puis renseigner GRAFANA_ADMIN_PASSWORD
docker compose up -d
docker compose ps
```

Les conteneurs redémarrent automatiquement avec la VM.

## Ajouter une cible à superviser

1. Ajouter la cible dans `inventaire/inventaire.yaml`.
2. Régénérer la configuration :
   ```bash
   source ~/venv-supervision/bin/activate
   python3 scripts/generer_config.py
   docker compose restart prometheus
   ```
3. Vérifier que la cible est UP dans **Status > Targets**.

## Structure du projet

```
supervision-hopital/
├── docker-compose.yml          Pile de supervision
├── inventaire/inventaire.yaml  Cibles supervisées
├── scripts/                    Générateur de configuration et outils de test
├── prometheus/                 Configuration générée et règles d'alerte
├── alertmanager/               Routage et envoi des alertes
├── grafana/                    Source de données et tableaux de bord
└── node-exporter/              Agent à installer sur chaque serveur supervisé
```
