INSERT INTO gold.jours_bien_etre (id_salarie, annee, nombre_activites, jours_bien_etre, jours_travailles_annuels)
VALUES (%(id_salarie)s, %(annee)s, %(nombre_activites)s, %(jours_bien_etre)s, %(jours_travailles_annuels)s)
ON CONFLICT (id_salarie, annee) DO UPDATE SET
    nombre_activites=EXCLUDED.nombre_activites, jours_bien_etre=EXCLUDED.jours_bien_etre,
    jours_travailles_annuels=EXCLUDED.jours_travailles_annuels;
