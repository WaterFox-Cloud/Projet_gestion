# -*- coding: utf-8 -*-
"""
service_tickets.py - Lien entre l'INTERFACE et le BACK END (version MySQL / MariaDB).

Contrat inchangé avec interface_tickets.py : mêmes noms de méthodes, mêmes formats.
Un ticket reste un dict :
    {"id": int, "titre": str, "description": str, "demandeur": str,
     "priorite": str, "statut": str, "cree_le": str}

En cas d'erreur, une exception est levée : l'interface affiche son message.

Classes :
    Ticket         objet métier (validation + conversions dict / ligne SQL)
    TicketService  fonctions CRUD (lister, creer, modifier, supprimer, rechercher)

Connexion : voir db.py   |   Dépendance : pip install -r requirements.txt
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from db import Database

STATUTS = ["Ouvert", "En cours", "Résolu", "Fermé"]
PRIORITES = ["Basse", "Normale", "Haute", "Critique"]

SQL_CREER_TABLE = """
CREATE TABLE IF NOT EXISTS ticket (
    id_ticket   INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    titre       VARCHAR(150) NOT NULL,
    description TEXT DEFAULT NULL,
    demandeur   VARCHAR(100) NOT NULL,
    priorite    ENUM('Basse','Normale','Haute','Critique') NOT NULL DEFAULT 'Normale',
    statut      ENUM('Ouvert','En cours','Résolu','Fermé') NOT NULL DEFAULT 'Ouvert',
    cree_le     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
"""

SQL_SELECT = (
    "SELECT id_ticket AS id, titre, description, demandeur, priorite, statut, cree_le "
    "FROM ticket"
)

CHAMPS_MODIFIABLES = ("titre", "description", "demandeur", "priorite", "statut")


# ---------------------------------------------------------------- OBJET METIER
@dataclass
class Ticket:
    titre: str
    demandeur: str
    description: str = ""
    priorite: str = "Normale"
    statut: str = "Ouvert"
    id: Optional[int] = None
    cree_le: Optional[object] = None  # datetime (ou texte) lu en base

    def valider(self):
        """Lève ValueError si le ticket est invalide."""
        if not (self.titre or "").strip():
            raise ValueError("Le titre est obligatoire.")
        if not (self.demandeur or "").strip():
            raise ValueError("Le demandeur est obligatoire.")
        if self.priorite not in PRIORITES:
            raise ValueError(f"Priorité invalide : {self.priorite!r} (attendu : {', '.join(PRIORITES)}).")
        if self.statut not in STATUTS:
            raise ValueError(f"Statut invalide : {self.statut!r} (attendu : {', '.join(STATUTS)}).")

    @classmethod
    def depuis_dict(cls, donnees):
        return cls(
            titre=(donnees.get("titre") or "").strip(),
            demandeur=(donnees.get("demandeur") or "").strip(),
            description=(donnees.get("description") or "").strip(),
            priorite=donnees.get("priorite") or "Normale",
            statut=donnees.get("statut") or "Ouvert",
        )

    @classmethod
    def depuis_ligne(cls, ligne):
        """Construit un Ticket à partir d'une ligne SQL (dict)."""
        return cls(
            id=ligne["id"],
            titre=ligne["titre"],
            description=ligne["description"] or "",
            demandeur=ligne["demandeur"],
            priorite=ligne["priorite"],
            statut=ligne["statut"],
            cree_le=ligne["cree_le"],
        )

    def vers_dict(self):
        """Format attendu par l'interface."""
        if isinstance(self.cree_le, datetime):
            date = self.cree_le.strftime("%d/%m/%Y %H:%M")
        else:
            date = str(self.cree_le or "")
        return {
            "id": self.id,
            "titre": self.titre,
            "description": self.description,
            "demandeur": self.demandeur,
            "priorite": self.priorite,
            "statut": self.statut,
            "cree_le": date,
        }


# ---------------------------------------------------------------- CRUD
class TicketService:
    def __init__(self, db=None, creer_table=True):
        self.db = db or Database()
        if creer_table:
            with self.db.curseur(commit=True) as cur:
                cur.execute(SQL_CREER_TABLE)

    # ----- Rechercher -----
    def lister(self):
        """Retourne tous les tickets (list[dict]), du plus récent au plus ancien."""
        with self.db.curseur() as cur:
            cur.execute(SQL_SELECT + " ORDER BY id_ticket DESC")
            return [Ticket.depuis_ligne(l).vers_dict() for l in cur.fetchall()]

    def obtenir(self, ticket_id):
        """Retourne un ticket (dict) ou None s'il n'existe pas."""
        with self.db.curseur() as cur:
            cur.execute(SQL_SELECT + " WHERE id_ticket = %s", (ticket_id,))
            ligne = cur.fetchone()
        return Ticket.depuis_ligne(ligne).vers_dict() if ligne else None

    def rechercher(self, terme="", statut=None, priorite=None):
        """Recherche partielle (titre, description, demandeur), filtrable par statut / priorité."""
        conditions, params = [], []
        if terme and terme.strip():
            motif = f"%{terme.strip()}%"
            conditions.append("(titre LIKE %s OR description LIKE %s OR demandeur LIKE %s)")
            params += [motif, motif, motif]
        if statut:
            conditions.append("statut = %s")
            params.append(statut)
        if priorite:
            conditions.append("priorite = %s")
            params.append(priorite)

        sql = SQL_SELECT
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        sql += " ORDER BY id_ticket DESC"

        with self.db.curseur() as cur:
            cur.execute(sql, params)
            return [Ticket.depuis_ligne(l).vers_dict() for l in cur.fetchall()]

    # ----- Ajouter -----
    def creer(self, donnees):
        """Crée un ticket (titre, description, demandeur, priorite, statut). Retourne son id."""
        ticket = Ticket.depuis_dict(donnees)
        ticket.valider()
        with self.db.curseur(commit=True) as cur:
            cur.execute(
                "INSERT INTO ticket (titre, description, demandeur, priorite, statut) "
                "VALUES (%s, %s, %s, %s, %s)",
                (ticket.titre, ticket.description, ticket.demandeur, ticket.priorite, ticket.statut),
            )
            return cur.lastrowid

    # ----- Modifier -----
    def modifier(self, ticket_id, donnees):
        """Met à jour les champs fournis d'un ticket (les autres restent inchangés)."""
        actuel = self.obtenir(ticket_id)
        if actuel is None:
            raise LookupError(f"Ticket #{ticket_id} introuvable.")

        # On fusionne puis on valide l'ensemble : refuse un titre vide, une priorité inconnue, etc.
        fusion = {**actuel, **{k: v for k, v in donnees.items() if k in CHAMPS_MODIFIABLES}}
        ticket = Ticket.depuis_dict(fusion)
        ticket.valider()

        with self.db.curseur(commit=True) as cur:
            cur.execute(
                "UPDATE ticket SET titre = %s, description = %s, demandeur = %s, "
                "priorite = %s, statut = %s WHERE id_ticket = %s",
                (ticket.titre, ticket.description, ticket.demandeur,
                 ticket.priorite, ticket.statut, ticket_id),
            )

    # ----- Supprimer -----
    def supprimer(self, ticket_id):
        """Supprime un ticket. Retourne True s'il existait, False sinon."""
        with self.db.curseur(commit=True) as cur:
            cur.execute("DELETE FROM ticket WHERE id_ticket = %s", (ticket_id,))
            return cur.rowcount > 0
