"""Envoyer sur Slack les nouvelles activités saisies dans Streamlit."""

import os
from time import sleep

import requests

from utils import database


def envoyer_nouvelles_activites():

    """Publier au maximum dix activités, puis mémoriser celles déjà publiées."""

    with database.ouvrir_connexion() as connexion:
        # ouvrir_connexion charge aussi le .env pour un lancement local sur Windows.

        webhook = os.getenv("SLACK_WEBHOOK_URL")
        if not webhook:
            raise ValueError("SLACK_WEBHOOK_URL absent : configurer le webhook Slack.")

        with connexion.cursor() as curseur:
            # recuperer les activités saisies et qui ne sont pas dans la table des messages envoyés "slack_envoyés"
            curseur.execute("""
                SELECT a.id_activite, s.prenom, s.nom, a.type,
                       a.distance_m, a.date_debut, a.date_fin, a.commentaire
                FROM silver.activites AS a
                JOIN silver.salaries AS s ON s.id_salarie = a.id_salarie
                WHERE a.id_activite LIKE 'saisie-%'
                  AND NOT EXISTS (
                      SELECT 1 FROM public.slack_envoyes AS e
                      WHERE e.id_activite = a.id_activite
                  )
                ORDER BY a.date_debut, a.id_activite
                LIMIT 10;
            """)

            activites = curseur.fetchall()

            for numero, activite in enumerate(activites):
                # recuperation des colonnes des activités retournées par la requete de recuperation dans la table activité
                identifiant, prenom, nom, sport, distance, debut, fin, commentaire = activite
                minutes = int((fin - debut).total_seconds() // 60)
                message = f"Bravo {prenom} {nom} ! {sport} : {minutes} min"
                if distance is not None:
                    km = f"{distance / 1000:.1f}".replace(".", ",")
                    message += f", {km} km"
                message += ". 🏅"
                if commentaire:
                    message += f"\n💬 {commentaire[:200]}"
                # Neutraliser les mentions involontaires et les balises Slack.
                message = message.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("@", "＠")

                # Slack limite les webhooks à environ un message par seconde.
                if numero:
                    sleep(1)
                try:
                    # Envoyer l'activité vers slack :
                    reponse = requests.post(webhook, json={"text": message}, timeout=10)
                except requests.RequestException:
                    # Éviter d'imprimer l'URL secrète dans les logs Kestra.
                    raise RuntimeError("Connexion Slack impossible ; envoi non confirmé.") from None
                if reponse.status_code != 200 or reponse.text.strip() != "ok":
                    raise RuntimeError(f"Slack a refusé le message (HTTP {reponse.status_code}).")

                # stocker l'activité publié dans la table public.slack.
                curseur.execute(
                    "INSERT INTO public.slack_envoyes (id_activite) VALUES (%s) ON CONFLICT DO NOTHING;",
                    (identifiant,),
                )
                connexion.commit()

    print(f"Messages Slack envoyés : {len(activites)}")


if __name__ == "__main__":
    envoyer_nouvelles_activites()
