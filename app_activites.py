"""Formulaire local du POC : déclarer une activité pour le prochain traitement."""

import json
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

import psycopg
import streamlit as st

from utils import database

DOSSIER_SAISIE = Path(__file__).resolve().parent / "data" / "saisie"
FUSEAU = ZoneInfo("Europe/Paris")

st.set_page_config(page_title="Déclarer une activité", page_icon="🏃")
st.title("Déclarer une activité sportive")
st.caption("Renseignez une séance terminée. Les indicateurs seront actualisés au prochain traitement.")

# Garder une confirmation après l'enregistrement, sans soumettre deux fois la séance.
if "derniere_declaration" in st.session_state:
    st.success("Votre déclaration est enregistrée et en attente de traitement.")
    if st.button("Déclarer une autre activité"):
        del st.session_state["derniere_declaration"]
        st.rerun()
    st.stop()

# Lire uniquement les informations nécessaires au choix du salarié et au contrôle de date.
try:
    with database.ouvrir_connexion() as connexion:
        with connexion.cursor() as curseur:
            curseur.execute("""
                SELECT id_salarie, nom, prenom, date_embauche
                FROM silver.salaries ORDER BY nom, prenom, id_salarie;
            """)
            salaries = curseur.fetchall()
except psycopg.Error:
    st.error("Impossible de lire la liste des salariés. Vérifiez que PostgreSQL est démarré.")
    st.stop()

if not salaries:
    st.info("La liste des salariés doit être chargée avant de déclarer une activité.")
    st.stop()

maintenant = datetime.now(FUSEAU).replace(second=0, microsecond=0)
debut_defaut = maintenant - timedelta(hours=1)
fin_defaut = maintenant - timedelta(minutes=15)

# Regrouper les saisies : le fichier est créé uniquement au clic sur Enregistrer.
with st.form("nouvelle_activite"):
    salarie = st.selectbox(
        "Salarié", salaries,
        format_func=lambda ligne: f"{ligne[2]} {ligne[1]} — {ligne[0]}",
        key="salarie",
    )
    type_activite = st.text_input(
        "Type d'activité", value="Course à pied", key="type_activite",
        help="Par exemple : Course à pied, Randonnée, Escalade, Natation…",
    )
    gauche, droite = st.columns(2)
    with gauche:
        date_debut = st.date_input("Date de début", value=debut_defaut.date(), key="date_debut")
        heure_debut = st.time_input("Heure de début", value=debut_defaut.time(), key="heure_debut")
    with droite:
        date_fin = st.date_input("Date de fin", value=fin_defaut.date(), key="date_fin")
        heure_fin = st.time_input("Heure de fin", value=fin_defaut.time(), key="heure_fin")
    distance = st.number_input("Distance en mètres", min_value=0, value=5000, step=100, key="distance")
    sans_distance = st.checkbox(
        "La distance n'est pas pertinente pour cette activité", key="sans_distance",
        help="À cocher notamment pour l'escalade.",
    )
    commentaire = st.text_area("Commentaire (facultatif)", key="commentaire")
    envoyer = st.form_submit_button("Enregistrer la déclaration")

if envoyer:
    debut = datetime.combine(date_debut, heure_debut, tzinfo=FUSEAU)
    fin = datetime.combine(date_fin, heure_fin, tzinfo=FUSEAU)

    # Contrôles essentiels avant d'écrire : type renseigné et dates cohérentes.
    if not type_activite.strip():
        st.error("Renseignez le type d'activité.")
    elif fin <= debut:
        st.error("La fin doit être postérieure au début de l'activité.")
    elif fin > datetime.now(FUSEAU):
        st.error("Déclarez une activité déjà terminée.")
    elif debut.date() < salarie[3]:
        st.error("L'activité ne peut pas précéder votre date d'embauche.")
    else:
        # L'identifiant est automatique ; conserver exactement les sept champs attendus.
        identifiant = f"saisie-{uuid4().hex}"
        activite = {
            "id_activite": identifiant,
            "id_salarie": int(salarie[0]),
            "date_debut": debut.isoformat(),
            "type": type_activite.strip(),
            "distance_m": None if sans_distance or type_activite.strip().casefold() == "escalade" else int(distance),
            "date_fin": fin.isoformat(),
            "commentaire": commentaire.strip() or None,
        }

        # Publier un fichier complet : le pipeline ne lit que les fichiers .json.
        DOSSIER_SAISIE.mkdir(parents=True, exist_ok=True)
        temporaire = DOSSIER_SAISIE / f"{identifiant}.tmp"
        temporaire.write_text(json.dumps([activite], ensure_ascii=False, indent=2), encoding="utf-8")
        temporaire.replace(DOSSIER_SAISIE / f"{identifiant}.json")
        st.session_state["derniere_declaration"] = identifiant
        st.rerun()
