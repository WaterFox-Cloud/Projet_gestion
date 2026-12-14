# -*- coding: utf-8 -*-
"""
db.py - Connexion MySQL/MariaDB partagée par tout le projet.

Avant : une nouvelle connexion était ouverte (et fermée) à CHAQUE opération,
dans deux copies différentes de la classe Database.
Maintenant : une seule connexion, réutilisée, qui se reconnecte toute seule si elle tombe.

Variables d'environnement possibles : GESTION_DB_HOST, _PORT, _USER, _PASSWORD, _NAME
(valeurs XAMPP par défaut).
"""

import os
from contextlib import contextmanager

CONFIG_BDD = {
    "host": os.environ.get("GESTION_DB_HOST", "127.0.0.1"),
    "port": int(os.environ.get("GESTION_DB_PORT", "3306")),
    "user": os.environ.get("GESTION_DB_USER", "root"),
    "password": os.environ.get("GESTION_DB_PASSWORD", ""),
    "database": os.environ.get("GESTION_DB_NAME", "gestion"),
}

# Erreurs de clés étrangères, traduites en messages lisibles
MESSAGES_ERREUR = {
    1451: "Suppression impossible : cet élément est utilisé ailleurs (commande ou ligne de commande).",
    1452: "Référence invalide : le client, le produit ou la commande indiqué n'existe pas.",
}


class Database:
    """Une connexion réutilisée ; commit / rollback automatiques par bloc `with`."""

    def __init__(self, config=None):
        self.config = dict(config or CONFIG_BDD)
        self._cnx = None

    def _connexion(self):
        try:
            import mysql.connector
        except ImportError:
            raise RuntimeError(
                "Le module mysql-connector-python est absent. "
                "Installez-le avec : pip install -r requirements.txt"
            )
        # is_connected() fait un simple ping : bien moins cher qu'une nouvelle connexion
        if self._cnx is None or not self._cnx.is_connected():
            try:
                # autocommit : les lectures voient toujours des données à jour
                self._cnx = mysql.connector.connect(
                    **self.config, charset="utf8mb4", autocommit=True
                )
            except mysql.connector.Error as e:
                self._cnx = None
                raise ConnectionError(
                    f"Connexion à la base « {self.config['database']} » impossible : {e}"
                ) from e
        return self._cnx

    @contextmanager
    def curseur(self, commit=False):
        """commit=True : tout le bloc forme UNE transaction (validée à la fin, annulée en cas d'erreur)."""
        import mysql.connector

        cnx = self._connexion()
        cur = cnx.cursor(dictionary=True)
        try:
            if commit:
                cnx.start_transaction()
            yield cur
            if commit:
                cnx.commit()
        except mysql.connector.Error as e:
            if commit:
                cnx.rollback()
            raise RuntimeError(MESSAGES_ERREUR.get(e.errno, f"Erreur base de données : {e}")) from e
        except Exception:
            if commit:
                cnx.rollback()
            raise
        finally:
            cur.close()

    def fermer(self):
        if self._cnx is not None:
            try:
                self._cnx.close()
            finally:
                self._cnx = None
