import hashlib
import mysql.connector

mot_de_passe = "Admin123!"
mot_de_passe_hash = hashlib.sha256(mot_de_passe.encode("utf-8")).hexdigest()

conn = mysql.connector.connect(
    host="127.0.0.1",
    user="root",
    password="",
    database="gestion",
)
cursor = conn.cursor()

sql = """
INSERT IGNORE INTO utilisateur (identifiant, mot_de_passe, nom_complet, role, actif)
VALUES (%s, %s, %s, %s, 1)
"""
cursor.execute(sql, ("admin", mot_de_passe_hash, "Administrateur", "admin"))
conn.commit()

cursor.close()
conn.close()
print("Compte admin prêt. Hash :", mot_de_passe_hash)