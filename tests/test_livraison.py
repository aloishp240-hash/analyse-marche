"""Tests hors ligne de la reprise des envois entre deux exécutions."""
import io
import os
import unittest
from contextlib import chdir, redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import envoyer
from court_terme import boite, livraison


class TestLivraison(unittest.TestCase):
    def setUp(self):
        self.enterContext(chdir(self.enterContext(TemporaryDirectory())))
        self.enterContext(patch.dict(os.environ, TELEGRAM_TOKEN="test-bot", TELEGRAM_CHAT_ID="test-chat"))
        self.file = Path("agent/telegram-attente.fernet")

    def test_reprise_apres_perte_du_fichier_local(self):
        with patch.object(boite, "lire", return_value=["premier", "deuxième"]), \
                patch.object(envoyer, "envoyer_telegram") as appel:
            self.assertEqual(envoyer.main(["--preparer", "agent"]), 0)
            appel.assert_not_called()
        contenu = self.file.read_text()
        self.assertNotIn("premier", contenu)
        self.assertNotIn("test-bot", contenu)
        self.assertNotIn("test-chat", contenu)
        with patch.object(envoyer, "envoyer_telegram", side_effect=[None, RuntimeError("information privée")]), \
                redirect_stderr(io.StringIO()) as erreurs:
            self.assertEqual(envoyer.main(["--expedier", "agent"]), 1)
        self.assertNotIn("information privée", erreurs.getvalue())
        # Le runner suivant ne retrouve que la file chiffrée, aucun événement nouveau.
        with patch.object(boite, "lire", return_value=[]), patch.object(envoyer, "envoyer_telegram") as appel:
            self.assertEqual(envoyer.main(["--preparer", "agent"]), 0)
            self.assertEqual(envoyer.main(["--expedier", "agent"]), 0)
            self.assertEqual(envoyer.main(["--expedier", "agent"]), 0)
            appel.assert_called_once_with("deuxième")
        self.assertFalse(self.file.exists())

    def test_panne_totale_et_arrivee_de_nouveaux_messages(self):
        livraison.preparer("agent", ["ancien"])
        avant = self.file.read_bytes()
        with patch.object(envoyer, "envoyer_telegram", side_effect=TimeoutError), redirect_stderr(io.StringIO()):
            self.assertEqual(envoyer.main(["--expedier", "agent"]), 1)
        self.assertEqual(self.file.read_bytes(), avant)
        livraison.preparer("agent", ["nouveau"])
        livraison.preparer("copie", ["achat"])
        recus = []
        self.assertEqual(livraison.expedier("agent", recus.append), 0)
        self.assertEqual(recus, ["ancien", "nouveau"])
        self.assertEqual(livraison.expedier("copie", recus.append), 0)
        self.assertEqual(recus, ["ancien", "nouveau", "achat"])

    def test_ne_transmet_rien_a_un_autre_chat(self):
        livraison.preparer("agent", ["prive"])
        avant = self.file.read_bytes()
        recus = []
        with patch.dict(os.environ, TELEGRAM_CHAT_ID="autre"), redirect_stderr(io.StringIO()):
            self.assertEqual(livraison.expedier("agent", recus.append), 1)
        self.assertEqual(recus, [])
        self.assertEqual(self.file.read_bytes(), avant)
        self.assertEqual(livraison.expedier("agent", recus.append), 0)
        self.assertEqual(recus, ["prive"])

    def test_ligne_illisible_preservee_sans_bloquer_les_autres(self):
        self.file.parent.mkdir()
        self.file.write_bytes(b"illisible\n")
        livraison.preparer("agent", ["valide"])
        recus = []
        with redirect_stderr(io.StringIO()):
            self.assertEqual(livraison.expedier("agent", recus.append), 1)
        self.assertEqual(recus, ["valide"])
        self.assertEqual(self.file.read_bytes(), b"illisible\n")

    def test_boite_locale_illisible_non_ecrasee(self):
        local = Path("locale.json")
        local.write_text("invalid")
        with self.assertRaises(ValueError):
            boite.deposer("test", local)
        self.assertEqual(local.read_text(), "invalid")

    def test_dry_run_ne_modifie_rien(self):
        with patch.object(boite, "lire", return_value=["test"]), patch.object(boite, "ecrire") as ecrire, \
                patch.object(envoyer, "envoyer_telegram") as appel, redirect_stdout(io.StringIO()):
            self.assertEqual(envoyer.main(["--dry-run"]), 0)
            appel.assert_not_called()
            ecrire.assert_not_called()
        self.assertFalse(self.file.exists())
