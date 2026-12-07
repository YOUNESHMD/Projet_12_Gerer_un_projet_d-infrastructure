INSERT INTO gold.primes_sportives (
    id_salarie, annee, salaire_brut, taux_prime, statut_controle, prime_sportive,
    bu, sport_declare, moyen_deplacement, empreinte_entree, statut_api, seuil_m, distance_m
) VALUES (
    %(id_salarie)s, %(annee)s, %(salaire_brut)s, %(taux_prime)s, %(statut_controle)s, %(prime_sportive)s,
    %(bu)s, %(sport_declare)s, %(moyen_deplacement)s, %(empreinte_entree)s, %(statut_api)s, %(seuil_m)s, %(distance_m)s
)
ON CONFLICT (id_salarie, annee) DO UPDATE SET
    salaire_brut=EXCLUDED.salaire_brut, taux_prime=EXCLUDED.taux_prime,
    statut_controle=EXCLUDED.statut_controle, prime_sportive=EXCLUDED.prime_sportive,
    bu=EXCLUDED.bu, sport_declare=EXCLUDED.sport_declare, moyen_deplacement=EXCLUDED.moyen_deplacement,
    empreinte_entree=EXCLUDED.empreinte_entree, statut_api=EXCLUDED.statut_api,
    seuil_m=EXCLUDED.seuil_m, distance_m=EXCLUDED.distance_m, date_calcul=CURRENT_TIMESTAMP;
