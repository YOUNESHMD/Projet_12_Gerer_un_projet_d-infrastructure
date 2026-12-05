"""Vérifier la cohérence des activités après le chargement du pipeline."""

from utils import database


def verifier_qualite():
    """Compter les anomalies ; signaler un échec à Kestra si nécessaire."""
    with database.ouvrir_connexion() as connexion:
        with connexion.cursor() as curseur:
            curseur.execute("""
                SELECT
                    COUNT(*) AS total,
                    COUNT(*) FILTER (WHERE a.distance_m < 0) AS distances_negatives,
                    COUNT(*) FILTER (WHERE a.date_fin <= a.date_debut) AS dates_invalides,
                    COUNT(*) FILTER (WHERE a.date_debut > NOW()) AS dates_futures,
                    COUNT(*) FILTER (
                        WHERE (a.date_debut AT TIME ZONE 'Europe/Paris')::date
                              < s.date_embauche
                    ) AS avant_embauche,
                    COUNT(*) FILTER (WHERE s.id_salarie IS NULL) AS salaries_inconnus
                FROM silver.activites AS a
                LEFT JOIN silver.salaries AS s ON s.id_salarie = a.id_salarie;
            """)
            total, distances, dates, futures, embauche, inconnus = curseur.fetchone()

    # Ces nombres sont visibles dans les logs de l'exécution Kestra.
    anomalies = {
        "distances négatives": distances,
        "dates de fin invalides": dates,
        "activités futures": futures,
        "activités avant embauche": embauche,
        "salariés inconnus": inconnus,
    }
    print("Activités contrôlées :", total)
    for libelle, nombre in anomalies.items():
        print(f"{libelle} : {nombre}")

    if total == 0 or any(anomalies.values()):
        raise ValueError("Contrôle qualité échoué : vérifier les nombres ci-dessus.")
    print("Contrôle qualité réussi.")


if __name__ == "__main__":
    verifier_qualite()
