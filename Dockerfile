# Version fixe de Kestra pour conserver la même base de construction.
FROM kestra/kestra:v2.0.14

# passage en mode administrateur pour avoir tous les droits d'installations
USER root

# Préparer un environnement Python Linux poc-venv.
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-venv \
    && rm -rf /var/lib/apt/lists/* \
    && /usr/bin/python3 -m venv /opt/poc-venv

# Installer les dépendances une fois, pendant la construction de l'image.
COPY requirements.txt /tmp/poc-requirements.txt

#Lecture de la liste requirements et installation des librairies
RUN /opt/poc-venv/bin/python -m pip install --no-cache-dir -r /tmp/poc-requirements.txt

# optimisation de Python en Forçant l'affichage immedia des informations dans kestra,
# et empêcher Python de créer des fichiers caches inutiles
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
