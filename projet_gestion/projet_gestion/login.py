# -*- coding: utf-8 -*-
"""Connexion et création de compte avant l'accès à la gestion des tickets."""

import hashlib
import tkinter as tk
from tkinter import messagebox, ttk

from interface_tickets import Application
from service_tickets import TicketService

SQL_CREER_TABLE_UTILISATEUR = """
CREATE TABLE IF NOT EXISTS utilisateur (
    id_utilisateur INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    identifiant    VARCHAR(80) NOT NULL UNIQUE,
    mot_de_passe   VARCHAR(255) NOT NULL,
    nom_complet    VARCHAR(100) DEFAULT NULL,
    role           ENUM('admin','technicien','utilisateur') NOT NULL DEFAULT 'utilisateur',
    actif          TINYINT(1) NOT NULL DEFAULT 1,
    cree_le        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
"""


def hacher_mot_de_passe(mot_de_passe: str) -> str:
    """Retourne le hash SHA-256 en minuscules."""
    return hashlib.sha256(mot_de_passe.encode("utf-8")).hexdigest()


def assurer_table_utilisateur(db):
    with db.curseur(commit=True) as cur:
        cur.execute(SQL_CREER_TABLE_UTILISATEUR)


def verifier_utilisateur(db, identifiant: str, mot_de_passe: str):
    with db.curseur() as cur:
        cur.execute(
            """
            SELECT id_utilisateur, identifiant, mot_de_passe, nom_complet, role, actif
            FROM utilisateur
            WHERE identifiant = %s
            LIMIT 1
            """,
            (identifiant,),
        )
        utilisateur = cur.fetchone()

    if not utilisateur:
        return None

    if not utilisateur["actif"]:
        return "INACTIF"

    if hacher_mot_de_passe(mot_de_passe) == utilisateur["mot_de_passe"]:
        return utilisateur

    return None


def creer_utilisateur(db, identifiant: str, mot_de_passe: str, nom_complet: str, role: str):
    with db.curseur(commit=True) as cur:
        cur.execute(
            """
            INSERT INTO utilisateur (identifiant, mot_de_passe, nom_complet, role, actif)
            VALUES (%s, %s, %s, %s, 1)
            """,
            (identifiant, hacher_mot_de_passe(mot_de_passe), nom_complet or None, role),
        )


class FenetreCreationCompte(tk.Toplevel):
    """Fenêtre pour créer un compte (ex. admin)."""

    def __init__(self, parent, db):
        super().__init__(parent)
        self.db = db
        self.title("Créer un compte")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        frm = ttk.Frame(self, padding=16)
        frm.pack(fill="both", expand=True)

        self.var_identifiant = tk.StringVar()
        self.var_nom = tk.StringVar()
        self.var_mdp = tk.StringVar()
        self.var_role = tk.StringVar(value="admin")

        ttk.Label(frm, text="Identifiant *").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Entry(frm, textvariable=self.var_identifiant, width=32).grid(row=0, column=1, pady=4)

        ttk.Label(frm, text="Nom complet").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Entry(frm, textvariable=self.var_nom, width=32).grid(row=1, column=1, pady=4)

        ttk.Label(frm, text="Mot de passe *").grid(row=2, column=0, sticky="w", pady=4)
        ttk.Entry(frm, textvariable=self.var_mdp, show="*", width=32).grid(row=2, column=1, pady=4)

        ttk.Label(frm, text="Rôle").grid(row=3, column=0, sticky="w", pady=4)
        ttk.Combobox(
            frm,
            textvariable=self.var_role,
            values=["admin", "technicien", "utilisateur"],
            state="readonly",
            width=29,
        ).grid(row=3, column=1, pady=4)

        boutons = ttk.Frame(frm)
        boutons.grid(row=4, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(boutons, text="Annuler", command=self.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(boutons, text="Créer", command=self.enregistrer).pack(side="right")

    def enregistrer(self):
        identifiant = self.var_identifiant.get().strip()
        nom = self.var_nom.get().strip()
        mdp = self.var_mdp.get()
        role = self.var_role.get()

        if not identifiant or not mdp:
            messagebox.showwarning("Champs requis", "Identifiant et mot de passe obligatoires.", parent=self)
            return

        try:
            creer_utilisateur(self.db, identifiant, mdp, nom, role)
        except Exception as exc:
            if "duplicate" in str(exc).lower() or "1062" in str(exc):
                messagebox.showerror("Identifiant déjà pris", "Cet identifiant existe déjà.", parent=self)
            else:
                messagebox.showerror("Erreur", str(exc), parent=self)
            return

        messagebox.showinfo("Compte créé", f"Compte '{identifiant}' ({role}) créé.", parent=self)
        self.destroy()


class FenetreLogin(tk.Tk):
    """Fenêtre de connexion préalable à `Application`."""

    def __init__(self, service: TicketService):
        super().__init__()
        self.service = service
        self.utilisateur_connecte = None

        self.title("Connexion — Gestion de tickets")
        self.geometry("400x250")
        self.resizable(False, False)

        cadre = ttk.Frame(self, padding=20)
        cadre.pack(fill="both", expand=True)

        ttk.Label(cadre, text="Connexion", font=("TkDefaultFont", 15, "bold")).pack(pady=(0, 12))

        ttk.Label(cadre, text="Identifiant").pack(anchor="w")
        self.champ_identifiant = ttk.Entry(cadre, width=36)
        self.champ_identifiant.pack(fill="x", pady=(2, 8))
        self.champ_identifiant.focus()

        ttk.Label(cadre, text="Mot de passe").pack(anchor="w")
        self.champ_mdp = ttk.Entry(cadre, width=36, show="*")
        self.champ_mdp.pack(fill="x", pady=(2, 14))

        self.champ_identifiant.bind("<Return>", lambda _e: self.valider_connexion())
        self.champ_mdp.bind("<Return>", lambda _e: self.valider_connexion())

        boutons = ttk.Frame(cadre)
        boutons.pack(fill="x")
        ttk.Button(boutons, text="Créer un compte", command=self.ouvrir_creation).pack(side="left")
        ttk.Button(boutons, text="Se connecter", command=self.valider_connexion).pack(side="right")

    def ouvrir_creation(self):
        fen = FenetreCreationCompte(self, self.service.db)
        self.wait_window(fen)

    def valider_connexion(self):
        identifiant = self.champ_identifiant.get().strip()
        mot_de_passe = self.champ_mdp.get()

        if not identifiant or not mot_de_passe:
            messagebox.showwarning("Champs requis", "Saisissez un identifiant et un mot de passe.", parent=self)
            return

        try:
            resultat = verifier_utilisateur(self.service.db, identifiant, mot_de_passe)
        except Exception as exc:
            messagebox.showerror("Erreur base de données", str(exc), parent=self)
            return

        if resultat == "INACTIF":
            messagebox.showerror("Compte inactif", "Ce compte utilisateur est désactivé.", parent=self)
            return
        if not resultat:
            messagebox.showerror("Connexion refusée", "Identifiant ou mot de passe incorrect.", parent=self)
            return

        self.utilisateur_connecte = resultat
        self.destroy()


def main():
    try:
        service = TicketService()
        assurer_table_utilisateur(service.db)
    except Exception as exc:
        racine = tk.Tk()
        racine.withdraw()
        messagebox.showerror("Démarrage impossible", str(exc))
        racine.destroy()
        return

    try:
        login = FenetreLogin(service)
        login.mainloop()

        if login.utilisateur_connecte is None:
            return

        role = login.utilisateur_connecte["role"]
        est_admin = role == "admin"
        nom = login.utilisateur_connecte["nom_complet"] or login.utilisateur_connecte["identifiant"]

        app = Application(service, est_admin=est_admin)
        app.title(f"Gestion de tickets — {nom} ({role})")
        app.mainloop()
    finally:
        service.db.fermer()


if __name__ == "__main__":
    main()