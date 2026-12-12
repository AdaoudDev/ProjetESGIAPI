from fastapi import FastAPI, HTTPException
from app import utils
import requests
import dotenv
import os

dotenv.load_dotenv()

app = FastAPI()
session = utils.requests.Session()

url = os.environ.get("DOCKER_API_URL")
if url is None:
    raise ValueError("L'URL de l'API Docker n'est pas définie dans les variables d'environnement.")

@app.get("/health")
def get_health():
    return {"status": "ok"}

@app.get("/containers")
def get_containers():
    try:
        response = utils.get_containers(url, session)
        return utils.format_containers(response)
    except utils.DockerConnectionError as e:
        raise HTTPException(status_code=503, detail=f"Impossible de se connecter à l'API Docker. Est ce que le service est démarré ? {str(e)}")
    except utils.DockerRequestError as e:
        raise HTTPException(status_code=500, detail=f"Impossible de récupérer les conteneurs. {str(e)}")
    
@app.get("/containers/{id}")
def get_container(id: str):
    try:
        response = utils.get_container_by_id(url, session, id)
        return utils.format_container_details(response)
    except utils.DockerNotFoundError:
        raise HTTPException(status_code=404, detail="Conteneur non trouvé")
    except utils.DockerConnectionError:
        raise HTTPException(status_code=503, detail=f"Impossible de se connecter à l'API Docker. Est ce que le service est démarré ? {str(e)}")
    except utils.DockerRequestError as e:
        raise HTTPException(status_code=500, detail=f"Impossible de récupérer les informations du conteneur. {str(e)}")