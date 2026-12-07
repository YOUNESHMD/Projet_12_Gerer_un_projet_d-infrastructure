-- Ce groupe peut consulter les vues Gold. Ajouter le compte de Power BI au groupe dans pgAdmin.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='poc_lecture_bi') THEN
        CREATE ROLE poc_lecture_bi NOLOGIN;
    END IF;
END $$;
GRANT USAGE ON SCHEMA gold TO poc_lecture_bi;
GRANT SELECT ON gold.v_bilan_annuel, gold.v_bilan_2026 TO poc_lecture_bi;
