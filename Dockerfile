# Image légère : notre backend Python n'a besoin de rien de plus qu'un runtime Python.
FROM python:3.12-slim

WORKDIR /app

# On installe d'abord les dépendances (mise en cache Docker : ça ne se refait
# pas à chaque changement de code, seulement quand requirements.txt change).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Puis on copie le reste du projet.
COPY . .

EXPOSE 8000

# UN SEUL processus : ne jamais ajouter --workers. Le regroupement des messages,
# la mémoire et le verrou d'escalade vivent en RAM ; avec plusieurs processus, le
# bot pourrait répondre deux fois à la même cliente sans aucune erreur visible.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
