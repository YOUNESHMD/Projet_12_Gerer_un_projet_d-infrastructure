"""Envoyer sur Slack les nouvelles activités validées par le pipeline."""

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
            print("Slack désactivé. Les notifications restent en attente.")
            return 0

        with connexion.cursor() as curseur:
            # Deux lancements concurrents ne doivent pas envoyer le même message.
            curseur.execute("SELECT pg_try_advisory_lock(1202602)")
            if not curseur.fetchone()[0]:
                print("Un autre envoi Slack est en cours.")
                return 0
            # Seules les activités validées sont placées dans la file au moment de publier Gold.
            curseur.execute("""
                SELECT q.id_activite, q.prenom, q.type, q.distance_m,
                       q.date_debut, q.date_fin, a.commentaire
                FROM public.slack_a_envoyer AS q
                JOIN silver.activites AS a ON a.id_activite = q.id_activite
                ORDER BY q.date_debut, q.id_activite LIMIT 10
            """)

            activites = curseur.fetchall()

            for numero, activite in enumerate(activites):
                # Lire aussi le commentaire saisi avec l'activité, s'il existe.
                identifiant, prenom, sport, distance, debut, fin, commentaire = activite
                minutes = int((fin - debut).total_seconds() // 60)
                message = f"Bravo {prenom} ! {sport} : {minutes} min"
                if distance is not None:
                    km = f"{distance / 1000:.1f}".replace(".", ",")
                    message += f", {km} km"
                message += ". 🏅"
                if commentaire and commentaire.strip():
                    message += f"\n« {commentaire.strip()} »"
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

                # Mémoriser le succès et retirer le message de la file dans la même transaction.
                curseur.execute(
                    "INSERT INTO public.slack_envoyes (id_activite) VALUES (%s) ON CONFLICT DO NOTHING;",
                    (identifiant,),
                )
                curseur.execute("DELETE FROM public.slack_a_envoyer WHERE id_activite=%s", (identifiant,))
                connexion.commit()

    print(f"Messages Slack envoyés : {len(activites)}")
    return len(activites)


if __name__ == "__main__":
    envoyer_nouvelles_activites()
