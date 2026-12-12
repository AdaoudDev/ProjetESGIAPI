from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Literal
from app.models import ConteneurACreer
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


@app.post("/containers", status_code=201)
def create_container(container: ConteneurACreer):
    try:
        response = utils.create_container(url, session, container)
        return response
        
    except utils.DockerAlreadyExistsError:
        raise HTTPException(status_code=409, detail="Conteneur déjà existant")
    except utils.DockerConnectionError:
        raise HTTPException(status_code=503, detail=f"Impossible de se connecter à l'API Docker. Est ce que le service est démarré ? {str(e)}")
    except utils.DockerRequestError as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors de la création du conteneur. {str(e)}")

@app.post("/containers/{id}/stop")
def stop_container(id: str):
    try:
        response = utils.stop_container(url, session, id)
        return response
    except utils.DockerNoChangeError:
        raise HTTPException(status_code=409, detail=f"Le conteneur {id} est déjà arrêté.")
    except utils.DockerNotFoundError:
        raise HTTPException(status_code=404, detail="Conteneur non trouvé")
    except utils.DockerConnectionError:
        raise HTTPException(status_code=503, detail=f"Impossible de se connecter à l'API Docker. Est ce que le service est démarré ? {str(e)}")
    except utils.DockerRequestError as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors de l'arrêt du conteneur. {str(e)}")

@app.post("/containers/{id}/start")
def start_container(id: str):
    try:
        response = utils.start_container(url, session, id)
        return response
    except utils.DockerNoChangeError:
        raise HTTPException(status_code=409, detail=f"Le conteneur {id} est déjà démarré.")
    except utils.DockerNotFoundError:
        raise HTTPException(status_code=404, detail="Conteneur non trouvé")
    except utils.DockerConnectionError:
        raise HTTPException(status_code=503, detail=f"Impossible de se connecter à l'API Docker. Est ce que le service est démarré ? {str(e)}")
    except utils.DockerRequestError as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors du démarrage du conteneur. {str(e)}")

@app.delete("/containers/{id}", status_code=204)
def remove_container(id: str):
    try:
        response = utils.remove_container(url, session, id)
        return response
    except utils.DockerNotFoundError:
        raise HTTPException(status_code=404, detail="Conteneur non trouvé")
    except utils.DockerConnectionError:
        raise HTTPException(status_code=503, detail=f"Impossible de se connecter à l'API Docker. Est ce que le service est démarré ? {str(e)}")
    except utils.DockerRequestError as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors de la suppression du conteneur. {str(e)}")