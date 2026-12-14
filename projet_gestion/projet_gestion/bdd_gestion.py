# -*- coding: utf-8 -*-
"""
bdd_gestion.py - Accès à la base MySQL/MariaDB « gestion » (schéma existant, AUCUNE modification).

    1. Classes et objets : Client, Produit, Commande, LigneCommande
    2. Connexion         : db.py (connexion partagée)
    3. Fonctions CRUD    : ClientDepot, ProduitDepot, CommandeDepot, LigneCommandeDepot
                           ajouter() / modifier() / supprimer() / rechercher...() / lister()

Dépendance : pip install mysql-connector-python
Démonstration : python3 bdd_gestion.py
"""

from dataclasses import dataclass, fields
from datetime import date
from decimal import Decimal
from typing import Optional

from db import Database

# ============================================================== 1. CLASSES ET OBJETS
# Les noms des attributs sont ceux des colonnes de la base.
@dataclass
class Client:
    nom: str
    prenom: str
    telephone: Optional[str] = None
    adresse: Optional[str] = None
    id_client: Optional[int] = None

    def valider(self):
        if not self.nom.strip() or not self.prenom.strip():
            raise ValueError("Le nom et le prénom du client sont obligatoires.")


@dataclass
class Produit:
    nom: str
    prix: float
    stock: int
    description: Optional[str] = None
    id_produit: Optional[int] = None

    def valider(self):
        if not self.nom.strip():
            raise ValueError("Le nom du produit est obligatoire.")
        if self.prix < 0 or self.stock < 0:
            raise ValueError("Le prix et le stock ne peuvent pas être négatifs.")


@dataclass
class Commande:
    date_commande: date
    id_client: Optional[int] = None
    montant_total: Optional[float] = None
    id_commande: Optional[int] = None


@dataclass
class LigneCommande:
    id_commande: Optional[int]
    id_produit: Optional[int]
    quantite: int
    prix_unitaire: float
    id_ligne: Optional[int] = None

    def valider(self):
        if self.quantite <= 0:
            raise ValueError("La quantité doit être supérieure à 0.")
        if self.prix_unitaire < 0:
            raise ValueError("Le prix unitaire ne peut pas être négatif.")


# ============================================================== 3. CRUD
class Depot:
    """CRUD générique. Une sous-classe indique seulement : table, clé primaire, classe, colonnes de recherche."""

    table = ""
    cle = ""
    classe = None
    colonnes_recherche = ()

    def __init__(self, db=None):
        self.db = db or Database()
        self.colonnes = [f.name for f in fields(self.classe) if f.name != self.cle]

    # ----- Ajouter -----
    def ajouter(self, objet):
        """Insère l'objet, renseigne son identifiant et le retourne."""
        self._valider(objet)
        marqueurs = ", ".join(["%s"] * len(self.colonnes))
        sql = f"INSERT INTO {self.table} ({', '.join(self.colonnes)}) VALUES ({marqueurs})"
        with self.db.curseur(commit=True) as cur:
            cur.execute(sql, [getattr(objet, c) for c in self.colonnes])
            nouvel_id = cur.lastrowid
        setattr(objet, self.cle, nouvel_id)
        return nouvel_id

    # ----- Modifier -----
    def modifier(self, objet):
        """Met à jour l'objet (il doit avoir son identifiant). Retourne False s'il n'existe pas."""
        identifiant = getattr(objet, self.cle)
        if identifiant is None:
            raise ValueError("L'objet à modifier n'a pas d'identifiant.")
        self._valider(objet)
        affectations = ", ".join(f"{c} = %s" for c in self.colonnes)
        sql = f"UPDATE {self.table} SET {affectations} WHERE {self.cle} = %s"
        with self.db.curseur(commit=True) as cur:
            cur.execute(sql, [getattr(objet, c) for c in self.colonnes] + [identifiant])
            if cur.rowcount > 0:  # ligne modifiée
                return True
            # rowcount = 0 : soit l'id n'existe pas, soit rien n'a changé -> on vérifie
            cur.execute(f"SELECT 1 FROM {self.table} WHERE {self.cle} = %s", (identifiant,))
            return cur.fetchone() is not None

    # ----- Supprimer -----
    def supprimer(self, identifiant):
        """Supprime par identifiant. Retourne True si une ligne a été supprimée."""
        with self.db.curseur(commit=True) as cur:
            cur.execute(f"DELETE FROM {self.table} WHERE {self.cle} = %s", (identifiant,))
            return cur.rowcount > 0

    # ----- Rechercher -----
    def rechercher_par_id(self, identifiant):
        with self.db.curseur() as cur:
            cur.execute(f"SELECT * FROM {self.table} WHERE {self.cle} = %s", (identifiant,))
            ligne = cur.fetchone()
        return self._depuis_ligne(ligne) if ligne else None

    def rechercher(self, terme):
        """Recherche partielle (LIKE) sur les colonnes de recherche de la table."""
        if not self.colonnes_recherche or not terme.strip():
            return []
        condition = " OR ".join(f"{c} LIKE %s" for c in self.colonnes_recherche)
        motif = f"%{terme.strip()}%"
        with self.db.curseur() as cur:
            cur.execute(
                f"SELECT * FROM {self.table} WHERE {condition} ORDER BY {self.cle}",
                [motif] * len(self.colonnes_recherche),
            )
            return [self._depuis_ligne(l) for l in cur.fetchall()]

    def lister(self):
        with self.db.curseur() as cur:
            cur.execute(f"SELECT * FROM {self.table} ORDER BY {self.cle}")
            return [self._depuis_ligne(l) for l in cur.fetchall()]

    # ----- Outils internes -----
    @staticmethod
    def _valider(objet):
        if hasattr(objet, "valider"):
            objet.valider()

    def _depuis_ligne(self, ligne):
        valeurs = {c: (float(v) if isinstance(v, Decimal) else v) for c, v in ligne.items()}
        return self.classe(**valeurs)


class ClientDepot(Depot):
    table, cle, classe = "client", "id_client", Client
    colonnes_recherche = ("nom", "prenom", "telephone")


class ProduitDepot(Depot):
    table, cle, classe = "produit", "id_produit", Produit
    colonnes_recherche = ("nom", "description")


class CommandeDepot(Depot):
    table, cle, classe = "commande", "id_commande", Commande
    colonnes_recherche = ("date_commande",)

    def rechercher_par_client(self, id_client):
        with self.db.curseur() as cur:
            cur.execute(
                "SELECT * FROM commande WHERE id_client = %s ORDER BY date_commande DESC, id_commande DESC",
                (id_client,),
            )
            return [self._depuis_ligne(l) for l in cur.fetchall()]

    def supprimer(self, id_commande):
        """Supprime la commande ET ses lignes, en une seule transaction."""
        with self.db.curseur(commit=True) as cur:
            cur.execute("DELETE FROM lignecommande WHERE id_commande = %s", (id_commande,))
            cur.execute("DELETE FROM commande WHERE id_commande = %s", (id_commande,))
            return cur.rowcount > 0

    def recalculer_montant(self, id_commande):
        """montant_total = somme(quantite x prix_unitaire) des lignes de la commande."""
        with self.db.curseur(commit=True) as cur:
            cur.execute(
                "UPDATE commande SET montant_total = ("
                "SELECT COALESCE(SUM(quantite * prix_unitaire), 0) "
                "FROM lignecommande WHERE id_commande = %s) WHERE id_commande = %s",
                (id_commande, id_commande),
            )


class LigneCommandeDepot(Depot):
    table, cle, classe = "lignecommande", "id_ligne", LigneCommande

    def __init__(self, db=None):
        super().__init__(db)
        self._commandes = CommandeDepot(self.db)

    def rechercher_par_commande(self, id_commande):
        with self.db.curseur() as cur:
            cur.execute(
                "SELECT * FROM lignecommande WHERE id_commande = %s ORDER BY id_ligne", (id_commande,)
            )
            return [self._depuis_ligne(l) for l in cur.fetchall()]

    # Chaque changement de ligne met à jour le montant total de la commande.
    def ajouter(self, ligne):
        identifiant = super().ajouter(ligne)
        self._recalculer(ligne.id_commande)
        return identifiant

    def modifier(self, ligne):
        ancienne = self.rechercher_par_id(ligne.id_ligne) if ligne.id_ligne is not None else None
        modifiee = super().modifier(ligne)
        if modifiee:
            self._recalculer(ligne.id_commande)
            if ancienne and ancienne.id_commande != ligne.id_commande:
                self._recalculer(ancienne.id_commande)
        return modifiee

    def supprimer(self, id_ligne):
        ligne = self.rechercher_par_id(id_ligne)
        supprimee = super().supprimer(id_ligne)
        if ligne:
            self._recalculer(ligne.id_commande)
        return supprimee

    def _recalculer(self, id_commande):
        if id_commande is not None:
            self._commandes.recalculer_montant(id_commande)


# ============================================================== DEMONSTRATION
def _demo():
    """Teste chaque opération, puis supprime ce qu'elle a créé (la base retrouve son état initial)."""
    db = Database()
    clients, produits = ClientDepot(db), ProduitDepot(db)
    commandes, lignes = CommandeDepot(db), LigneCommandeDepot(db)

    print("== Client : ajouter / modifier / rechercher")
    client = Client("Dupont", "Jean", "0601020304", "12 rue des Lilas, Lille")
    clients.ajouter(client)
    client.telephone = "0699887766"
    clients.modifier(client)
    print(clients.rechercher_par_id(client.id_client))
    print(clients.rechercher("dup"))

    print("== Produit : ajouter / modifier / rechercher")
    produit = Produit("Clavier mécanique", 79.90, 25, "Clavier AZERTY rétroéclairé")
    produits.ajouter(produit)
    produit.prix = 69.90
    produits.modifier(produit)
    print(produits.rechercher("clavier"))

    print("== Commande + lignes (le total est recalculé)")
    commande = Commande(date.today(), client.id_client)
    commandes.ajouter(commande)
    ligne = LigneCommande(commande.id_commande, produit.id_produit, 2, produit.prix)
    lignes.ajouter(ligne)
    print(commandes.rechercher_par_id(commande.id_commande))
    ligne.quantite = 5
    lignes.modifier(ligne)
    print(commandes.rechercher_par_id(commande.id_commande))

    print("== Suppression d'un client qui a une commande (doit être refusée)")
    try:
        clients.supprimer(client.id_client)
    except RuntimeError as e:
        print("Refusé :", e)

    print("== Nettoyage")
    print(lignes.supprimer(ligne.id_ligne), commandes.supprimer(commande.id_commande),
          produits.supprimer(produit.id_produit), clients.supprimer(client.id_client))


if __name__ == "__main__":
    try:
        _demo()
    except (RuntimeError, ConnectionError, ValueError) as erreur:
        print("Erreur :", erreur)
