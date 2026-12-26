"""Boîte locale en clair, ignorée par git.

Sur Actions, envoyer.py chiffre les nouveaux messages avant le commit de l'état.
L'envoi se fait depuis la file persistante, uniquement après la réussite du push.
"""
import json
from pathlib import Path

BOITE = Path(__file__).resolve().parent.parent / "agent" / "a-envoyer.json"


def lire(chemin=BOITE):
    try:
        messages = json.loads(Path(chemin).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    if not isinstance(messages, list) or not all(isinstance(m, str) for m in messages):
        raise ValueError("Boîte Telegram invalide")
    return messages


def ecrire(messages, chemin=BOITE):
    chemin = Path(chemin)
    if not messages:
        chemin.unlink(missing_ok=True)
        return
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(messages, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def deposer(texte, chemin=BOITE):
    ecrire(lire(chemin) + [texte], chemin)
