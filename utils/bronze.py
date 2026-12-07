# permet de calculer une empreinte SHA-256 du fichier pour reconnaître sa version.
import hashlib

# Manipuler les chemins des fichiers et des dossiers :
from pathlib import Path

# Créer un dossier temporaire pour préparer la copie du fichier.
from tempfile import TemporaryDirectory

import json
from io import BytesIO

import pandas as pd
from psycopg.types.json import Jsonb

from utils.database import ouvrir_connexion


def archiver_source(chemin_fichier, source):
    """Conserver une copie du fichier et identifier sa version."""

    # Sources acceptées pour l'archivage des fichiers.
    if source not in {"rh", "sports", "activites"}:
        raise ValueError("Source inconnue : utiliser rh, sports ou activites.")

    # Retrouver la racine du projet indépendamment du dossier courant.
    racine_projet = Path(__file__).resolve().parents[1]
    fichier = Path(chemin_fichier)

    if not fichier.is_absolute():
        fichier = racine_projet / fichier

    # Lire le contenu exact du fichier et calculer son empreinte.
    contenu = fichier.read_bytes()
    empreinte = hashlib.sha256(contenu).hexdigest()

    # Utiliser l'empreinte comme nom pour identifier chaque version.
    dossier_archive = racine_projet / "data" / "bronze" / "fichiers" / source
    dossier_archive.mkdir(parents=True, exist_ok=True)

    archive = dossier_archive / f"{empreinte}{fichier.suffix.lower()}"

    # Créer l'archive lorsque cette version n'est pas encore présente.
    if not archive.exists():
        # Écrire la copie complètement avant de lui donner son nom définitif.
        with TemporaryDirectory(dir=dossier_archive) as dossier_temporaire:
            copie = Path(dossier_temporaire) / archive.name
            copie.write_bytes(contenu)
            copie.replace(archive)

    # Renvoyer les métadonnées nécessaires au futur lot d'ingestion.
    return {
        "source": source,
        "nom_fichier": fichier.name,
        "empreinte_sha256": empreinte,
        "chemin_archive": archive.relative_to(racine_projet).as_posix(),
    }



def enregistrer_lot_bronze(metadata):
    """Enregistrer un fichier archivé et ses lignes brutes une seule fois."""

    source = metadata["source"]

    # Requêtes fixes pour les trois sources autorisées.
    requetes = {
        "rh": (
            "INSERT INTO bronze.rh_brut "
            "(id_lot, numero_ligne, donnees) VALUES (%s, %s, %s)"
        ),
        "sports": (
            "INSERT INTO bronze.sports_bruts "
            "(id_lot, numero_ligne, donnees) VALUES (%s, %s, %s)"
        ),
        "activites": (
            "INSERT INTO bronze.activites_bruts "
            "(id_lot, numero_ligne, donnees) VALUES (%s, %s, %s)"
        ),
    }

    if source not in requetes:
        raise ValueError(
            "Source inconnue : utiliser rh, sports ou activites."
        )

    racine = Path(__file__).resolve().parents[1]
    chemin = racine / metadata["chemin_archive"]
    contenu = chemin.read_bytes()

    # Vérifier que le fichier correspond à l'empreinte attendue.
    if (
        hashlib.sha256(contenu).hexdigest()
        != metadata["empreinte_sha256"]
    ):
        raise ValueError(
            "L'empreinte du fichier archivé ne correspond pas."
        )

    if source == "activites":
        # Le JSON contient directement une liste d'activités.
        lignes = json.loads(contenu.decode("utf-8-sig"))

        if not isinstance(lignes, list) or any(
            not isinstance(ligne, dict) for ligne in lignes
        ):
            raise ValueError(
                "Le JSON doit contenir une liste d'objets."
            )

        premiere_ligne = 1

    else:
        # Lecture des fichiers Excel RH et sportifs.
        tableau = pd.read_excel(
            BytesIO(contenu),
            engine="openpyxl",
            dtype=object,
            keep_default_na=False,
        )

        lignes = json.loads(
            tableau.to_json(
                orient="records",
                date_format="iso",
                force_ascii=False,
                double_precision=15,
            )
        )

        # La première ligne de données suit l'en-tête Excel.
        premiere_ligne = 2

    # Le lot et ses lignes sont validés dans une même transaction.
    with ouvrir_connexion() as connexion:
        with connexion.cursor() as curseur:
            curseur.execute("""
                INSERT INTO bronze.lots_ingestion (
                    source,
                    nom_fichier,
                    empreinte_sha256,
                    chemin_archive,
                    nombre_lignes
                )
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (source, empreinte_sha256) DO NOTHING
                RETURNING id_lot;
            """, (
                source,
                metadata["nom_fichier"],
                metadata["empreinte_sha256"],
                metadata["chemin_archive"],
                len(lignes),
            ))

            # si aucune insertion n'a été faite on retourne False
            lot = curseur.fetchone()
            nouveau_lot = lot is not None

            if nouveau_lot:
                id_lot = lot[0]

                # Associer chaque ligne brute à son lot.
                enregistrements = [
                    (id_lot, numero, Jsonb(ligne))
                    for numero, ligne in enumerate(
                        lignes,
                        start=premiere_ligne,
                    )
                ]

                curseur.executemany(
                    requetes[source],
                    enregistrements,
                )

            else:
                # Retrouver le lot existant sans réinsérer ses lignes.
                curseur.execute("""
                    SELECT id_lot
                    FROM bronze.lots_ingestion
                    WHERE source = %s
                      AND empreinte_sha256 = %s;
                """, (
                    source,
                    metadata["empreinte_sha256"],
                ))

                id_lot = curseur.fetchone()[0]

    return {
        "source": source,
        "id_lot": id_lot,
        "nouveau_lot": nouveau_lot,
        "nombre_lignes": len(lignes),
        "lignes_inserees": len(lignes) if nouveau_lot else 0,
    }



def lire_lot_bronze(source, id_lot):
    """Relire les lignes d'un lot Bronze sous forme de DataFrame."""

    # Choisir la requête correspondant à la source.
    requetes = {
        "rh": (
            "SELECT donnees FROM bronze.rh_brut "
            "WHERE id_lot = %s ORDER BY numero_ligne"
        ),
        "sports": (
            "SELECT donnees FROM bronze.sports_bruts "
            "WHERE id_lot = %s ORDER BY numero_ligne"
        ),
    }

    if source not in requetes:
        raise ValueError("La source doit être 'rh'ou 'sports'.")

    with ouvrir_connexion() as connexion:
        with connexion.cursor() as curseur:
            # Vérifier l'existence du lot et son origine.
            curseur.execute("""
                SELECT source, nombre_lignes
                FROM bronze.lots_ingestion
                WHERE id_lot = %s;
            """, (id_lot,))

            lot = curseur.fetchone()

            if lot is None or lot[0] != source:
                raise ValueError("Lot introuvable ou source incohérente.")

            # Lire les objets JSONB, décodés en dictionnaires Python.
            curseur.execute(requetes[source], (id_lot,))
            lignes = [ligne[0] for ligne in curseur.fetchall()]

    # Vérifier que toutes les lignes annoncées sont présentes.
    if len(lignes) != lot[1]:
        raise ValueError("Le nombre de lignes du lot est incohérent.")

    return pd.DataFrame(lignes)

