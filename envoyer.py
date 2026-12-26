#!/usr/bin/env python3
"""Envoie les messages de la boîte locale, ou gère la file persistante de GitHub Actions.

Sans option, les échecs restent dans agent/a-envoyer.json. Sur Actions, --preparer
chiffre les nouveaux messages avant l'enregistrement de l'état. Après ce premier
push, --expedier livre les messages en attente. Enregistrer ensuite les retraits,
même si certains envois ont échoué. Une interruption après livraison mais avant
ce dernier push peut entraîner un doublon au prochain passage.
"""
import argparse
import sys

from court_terme import boite


def envoyer_telegram(texte):
    from commun import envoyer_telegram as envoyer
    envoyer(texte)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--preparer", choices=("agent", "copie"))
    mode.add_argument("--expedier", choices=("agent", "copie"))
    args = parser.parse_args(argv)
    if args.preparer or args.expedier:
        from court_terme import livraison
        if args.preparer:
            livraison.preparer(args.preparer, boite.lire())
            return 0
        return livraison.expedier(args.expedier, envoyer_telegram)

    messages = boite.lire()
    if args.dry_run:
        for texte in messages:
            print(texte + "\n")
        return 0
    restants = []
    for texte in messages:
        try:
            envoyer_telegram(texte)
        except Exception:
            print("Échec de l'envoi Telegram. Message conservé.", file=sys.stderr)
            restants.append(texte)
    boite.ecrire(restants)
    return 1 if restants else 0


if __name__ == "__main__":
    sys.exit(main())
