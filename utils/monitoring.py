"""Garder les résultats de chaque passage, même lorsqu’un contrôle bloque Gold."""

import os
from contextlib import contextmanager
from uuid import uuid4

from utils import database


@contextmanager
def suivre_execution(annee):
    """Ouvrir un suivi et empêcher deux publications simultanées, même en ligne de commande."""
    identifiant = uuid4()
    suivi = dict(id=identifiant, etape="Démarrage", lues=0, bronze=0, silver=0)
    with database.ouvrir_connexion() as connexion:
        connexion.autocommit = True
        connexion.execute("SELECT pg_advisory_lock(1202601)")
        connexion.execute("""
            INSERT INTO monitoring.executions (id_execution, execution_kestra, annee)
            VALUES (%s, %s, %s)
        """, (identifiant, os.getenv("POC_EXECUTION_KESTRA"), annee))
        print("Exécution :", identifiant, flush=True)
        statut, erreur = "OK", None
        try:
            yield suivi
        except Exception as exc:
            statut = "KO"
            # L’étape et les compteurs suffisent au diagnostic, sans enregistrer de ligne RH.
            erreur = f"{type(exc).__name__} pendant {suivi['etape']}"
            raise
        finally:
            connexion.execute("""
                UPDATE monitoring.executions SET date_fin=clock_timestamp(), statut=%s,
                    etape=%s, message_erreur=%s, lignes_lues=%s, lignes_bronze=%s, lignes_silver=%s
                WHERE id_execution=%s
            """, (statut, suivi["etape"], erreur, suivi["lues"], suivi["bronze"], suivi["silver"], identifiant))


def enregistrer_controles(id_execution, total, anomalies, id_lot=None):
    """Écrire les compteurs avant de signaler une erreur à Kestra."""
    if id_execution is None:
        return
    with database.ouvrir_connexion() as connexion, connexion.cursor() as curseur:
        curseur.executemany("""
            INSERT INTO monitoring.controles_qualite
                (id_execution, id_lot, nom_controle, lignes_controlees, nombre_anomalies, statut)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, [(id_execution, id_lot, nom, total, nombre, "KO" if nombre else "OK")
              for nom, nombre in anomalies.items()])
