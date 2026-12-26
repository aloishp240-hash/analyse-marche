"""Attente Telegram entre deux exécutions. Une ligne chiffrée et authentifiée par message.

Le dépôt est public. Seul le processus Telegram voit les secrets. Chaque boîte est liée
au bot, au destinataire et au portefeuille. Après un changement de configuration, les
anciennes lignes restent en attente jusqu'au retour des identifiants correspondants.
"""
import base64
import os
import sys
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


def boite_distante(dossier):
    jeton = os.environ.get("TELEGRAM_TOKEN")
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    if not jeton or not chat:
        raise ValueError("Identifiants Telegram absents")
    contexte = f"analyse-marche/telegram/v1/{dossier}/{chat}".encode()
    cle = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=contexte).derive(jeton.encode())
    return Path(dossier) / "telegram-attente.fernet", Fernet(base64.urlsafe_b64encode(cle))


def _lignes(chemin):
    try:
        return chemin.read_bytes().splitlines()
    except FileNotFoundError:
        return []


def _remplacer(chemin, lignes):
    if not lignes:
        chemin.unlink(missing_ok=True)
        return
    chemin.parent.mkdir(parents=True, exist_ok=True)
    temporaire = chemin.with_suffix(".tmp")
    temporaire.write_bytes(b"\n".join(lignes) + b"\n")
    temporaire.replace(chemin)


def preparer(dossier, messages):
    """Ajouter les nouvelles alertes à l'état qui sera enregistré AVANT l'envoi."""
    if not messages:
        return
    chemin, coffre = boite_distante(dossier)
    lignes = _lignes(chemin)
    lignes.extend(coffre.encrypt(texte.encode()) for texte in messages)
    _remplacer(chemin, lignes)


def expedier(dossier, envoyer):
    """Relire même les anciennes alertes et ne retirer que les envois confirmés."""
    chemin, coffre = boite_distante(dossier)
    lignes = _lignes(chemin)
    restants = []
    for ligne in lignes:
        try:
            texte = coffre.decrypt(ligne).decode()
        except (InvalidToken, UnicodeDecodeError):
            print("Alerte illisible conservée. Vérifier le bot et le destinataire.", file=sys.stderr)
            restants.append(ligne)
            continue
        try:
            envoyer(texte)
        except Exception:
            # Les détails de l'exception peuvent contenir le texte ou l'URL privée.
            print("Envoi Telegram en échec. Nouvel essai au prochain passage.", file=sys.stderr)
            restants.append(ligne)
    if restants != lignes:
        _remplacer(chemin, restants)
    return 1 if restants else 0
