# -*- coding: utf-8 -*-
"""Interface Tkinter de gestion de tickets (lancée via login.py)."""

import tkinter as tk
from tkinter import messagebox, ttk

from service_tickets import PRIORITES, STATUTS, TicketService


class Formulaire(tk.Toplevel):
    """Fenêtre de création / modification d'un ticket."""

    def __init__(self, parent, titre, ticket=None):
        super().__init__(parent)
        self.title(titre)
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.resultat = None
        t = ticket or {}

        frm = ttk.Frame(self, padding=15)
        frm.pack()

        self.titre = tk.StringVar(value=t.get("titre", ""))
        self.demandeur = tk.StringVar(value=t.get("demandeur", ""))
        self.priorite = tk.StringVar(value=t.get("priorite", "Normale"))
        self.statut = tk.StringVar(value=t.get("statut", "Ouvert"))

        ttk.Label(frm, text="Titre *").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Entry(frm, textvariable=self.titre, width=40).grid(row=0, column=1, pady=4)
        ttk.Label(frm, text="Demandeur *").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Entry(frm, textvariable=self.demandeur, width=40).grid(row=1, column=1, pady=4)
        ttk.Label(frm, text="Priorité").grid(row=2, column=0, sticky="w", pady=4)
        ttk.Combobox(
            frm,
            textvariable=self.priorite,
            values=PRIORITES,
            state="readonly",
            width=37,
        ).grid(row=2, column=1, pady=4)
        ttk.Label(frm, text="Statut").grid(row=3, column=0, sticky="w", pady=4)
        ttk.Combobox(
            frm,
            textvariable=self.statut,
            values=STATUTS,
            state="readonly",
            width=37,
        ).grid(row=3, column=1, pady=4)
        ttk.Label(frm, text="Description").grid(row=4, column=0, sticky="nw", pady=4)
        self.desc = tk.Text(frm, width=40, height=6, wrap="word")
        self.desc.grid(row=4, column=1, pady=4)
        self.desc.insert("1.0", t.get("description", ""))

        boutons = ttk.Frame(frm)
        boutons.grid(row=5, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(boutons, text="Annuler", command=self.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(boutons, text="Enregistrer", command=self.valider).pack(side="right")

    def valider(self):
        if not self.titre.get().strip() or not self.demandeur.get().strip():
            messagebox.showwarning("Champs requis", "Titre et demandeur obligatoires.", parent=self)
            return
        self.resultat = {
            "titre": self.titre.get().strip(),
            "demandeur": self.demandeur.get().strip(),
            "priorite": self.priorite.get(),
            "statut": self.statut.get(),
            "description": self.desc.get("1.0", "end").strip(),
        }
        self.destroy()


class Application(tk.Tk):
    COLONNES = (
        ("id", "N°", 50),
        ("titre", "Titre", 320),
        ("demandeur", "Demandeur", 140),
        ("priorite", "Priorité", 90),
        ("statut", "Statut", 90),
        ("cree_le", "Créé le", 130),
    )

    def __init__(self, service: TicketService, est_admin: bool = True):
        super().__init__()
        self.service = service
        self.est_admin = est_admin
        self.title("Gestion de tickets")
        self.geometry("850x420")

        barre = ttk.Frame(self, padding=10)
        barre.pack(fill="x")
        self.btn_nouveau = ttk.Button(barre, text="Nouveau", command=self.nouveau)
        self.btn_nouveau.pack(side="left")
        self.btn_modifier = ttk.Button(barre, text="Modifier", command=self.modifier)
        self.btn_modifier.pack(side="left", padx=6)
        self.btn_supprimer = ttk.Button(barre, text="Supprimer", command=self.supprimer)
        self.btn_supprimer.pack(side="left")

        cadre = ttk.Frame(self, padding=(10, 0, 10, 10))
        cadre.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(
            cadre,
            columns=[c[0] for c in self.COLONNES],
            show="headings",
            selectmode="browse",
        )
        for cid, texte, largeur in self.COLONNES:
            self.tree.heading(cid, text=texte)
            self.tree.column(cid, width=largeur, stretch=(cid == "titre"))
        sb = ttk.Scrollbar(cadre, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        if self.est_admin:
            self.tree.bind("<Double-1>", lambda _e: self.modifier())
        else:
            self.btn_nouveau.state(["disabled"])
            self.btn_modifier.state(["disabled"])
            self.btn_supprimer.state(["disabled"])

        self.rafraichir()

    def appeler(self, fonction, *args):
        try:
            return fonction(*args)
        except Exception as e:
            messagebox.showerror("Erreur", str(e))

    def rafraichir(self):
        tickets = self.appeler(self.service.lister)
        if tickets is None:
            return
        self.tree.delete(*self.tree.get_children())
        cles = [c[0] for c in self.COLONNES]
        for t in tickets:
            self.tree.insert("", "end", iid=str(t["id"]), values=[t[c] for c in cles])

    def selection(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Ticket", "Sélectionnez d'abord un ticket.")
            return None
        return int(sel[0])

    def nouveau(self):
        if not self.est_admin:
            return
        f = Formulaire(self, "Nouveau ticket")
        self.wait_window(f)
        if f.resultat:
            self.appeler(self.service.creer, f.resultat)
            self.rafraichir()

    def modifier(self):
        if not self.est_admin:
            return
        tid = self.selection()
        if tid is None:
            return
        ticket = self.appeler(self.service.obtenir, tid)
        if ticket is None:
            messagebox.showinfo("Ticket", "Ce ticket n'existe plus.")
            self.rafraichir()
            return
        f = Formulaire(self, f"Ticket #{tid}", ticket)
        self.wait_window(f)
        if f.resultat:
            self.appeler(self.service.modifier, tid, f.resultat)
            self.rafraichir()

    def supprimer(self):
        if not self.est_admin:
            return
        tid = self.selection()
        if tid is not None and messagebox.askyesno("Supprimer", f"Supprimer le ticket #{tid} ?"):
            self.appeler(self.service.supprimer, tid)
            self.rafraichir()


if __name__ == "__main__":
    racine = tk.Tk()
    racine.withdraw()
    messagebox.showwarning("Accès restreint", "Lancez l'application via login.py pour vous connecter.")
    racine.destroy()