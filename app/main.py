from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel, Field
from typing import Literal

from starlette.responses import PlainTextResponse
from app.models import ConteneurACreer, Alerte
from app import utils
import requests
import dotenv
import os
from app.securite import TokenVerifier
from app.netbox_client import NetBoxClient, NetBoxNotFoundError, NetBoxConnectionError, NetBoxNoChangeError
from app.utils import DockerConnectionError, DockerRequestError, DockerAlreadyExistsError, DockerNotFoundError, DockerNoChangeError


dotenv.load_dotenv()

app = FastAPI()
session = requests.Session()
netbox_client = NetBoxClient()


remediations = 0

url = os.environ.get("DOCKER_API_URL")
if url is None:
    raise ValueError("L'URL de l'API Docker n'est pas définie dans les variables d'environnement.")

admin_token = os.environ.get("API_TOKEN_ADMIN")
if admin_token is None:
    raise ValueError("Le token d'administration n'est pas défini dans les variables d'environnement.")

read_token = os.environ.get("API_TOKEN_READER")
if read_token is None:
    raise ValueError("Le token de lecture n'est pas défini dans les variables d'environnement.")

webhook_secret = os.environ.get("WEBHOOK_SECRET")
if webhook_secret is None:
    raise ValueError("Le secret du webhook n'est pas défini dans les variables d'environnement.")

token_verifier = TokenVerifier(read_token=read_token, admin_token=admin_token, webhook_secret=webhook_secret)

@app.get("/health")
def get_health():
    return {"status": "ok"}

@app.get("/containers",
         responses={200: {"description": "Liste des conteneurs"}, 503: {"description": "Service indisponible"}, 401: {"description": "Token invalide"}, 500: {"description": "Erreur interne du serveur"}})
def get_containers(authorization: str | None = Header(default=None, alias="Authorization")):
    if not token_verifier.verify_token_valid(authorization):
        raise HTTPException(status_code=401, detail="Token invalide")

    try:
        response = utils.get_containers(url, session)
        return utils.format_containers(response)
    except DockerConnectionError as e:
        raise HTTPException(status_code=503, detail=f"Impossible de se connecter à l'API Docker. Est ce que le service est démarré ? {str(e)}")
    except DockerRequestError as e:
        raise HTTPException(status_code=500, detail=f"Impossible de récupérer les conteneurs. {str(e)}")
    
@app.get("/containers/{identifiant}",
         responses={200: {"description": "Détails du conteneur"}, 404: {"description": "Conteneur non trouvé"}, 503: {"description": "Service indisponible"}, 401: {"description": "Token invalide"}, 500: {"description": "Erreur interne du serveur"}})
def get_container(identifiant: str, authorization: str | None = Header(default=None, alias="Authorization")):
    if not token_verifier.verify_token_valid(authorization):
        raise HTTPException(status_code=401, detail="Token invalide")
    try:
        response = utils.get_container_by_id(url, session, identifiant)
        return utils.format_container_details(response)
    except DockerNotFoundError:
        raise HTTPException(status_code=404, detail="Conteneur non trouvé")
    except DockerConnectionError as e:
        raise HTTPException(status_code=503, detail=f"Impossible de se connecter à l'API Docker. Est ce que le service est démarré ? {str(e)}")
    except DockerNoChangeError as e:
        raise HTTPException(status_code=304, detail=f"Le conteneur {identifiant} est déjà dans l'état souhaité. {str(e)}")
    except DockerRequestError as e:
        raise HTTPException(status_code=500, detail=f"Impossible de récupérer les informations du conteneur. {str(e)}")


@app.post("/containers", status_code=201,
          responses={201: {"description": "Conteneur créé"}, 409: {"description": "Conteneur déjà existant"}, 503: {"description": "Service indisponible"}, 401: {"description": "Token invalide"}, 403: {"description": "Accès refusé"}, 500: {"description": "Erreur interne du serveur"}})
def create_container(container: ConteneurACreer, authorization: str | None = Header(default=None, alias="Authorization")):
    if not token_verifier.verify_token_valid(authorization):
        raise HTTPException(status_code=401, detail="Token invalide")
    if not token_verifier.verify_token_admin(authorization):
        raise HTTPException(status_code=403, detail="Accès refusé : le token fourni n'a pas les droits nécessaires pour créer un conteneur.")
    try:
        response = utils.create_container(url, session, container)
        netbox_client.create_vm(container.name)
        return response
        
    except DockerAlreadyExistsError:
        raise HTTPException(status_code=409, detail="Conteneur déjà existant")
    except DockerConnectionError as e:
        raise HTTPException(status_code=503, detail=f"Impossible de se connecter à l'API Docker. Est ce que le service est démarré ? {str(e)}")
    except DockerRequestError as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors de la création du conteneur. {str(e)}")
    except NetBoxConnectionError as e:
        raise HTTPException(status_code=503, detail=f"Impossible de se connecter à NetBox. {str(e)}")
    except NetBoxNoChangeError as e:
        raise HTTPException(status_code=304, detail=f"La VM associée au conteneur {container.name} est déjà active. {str(e)}")

@app.post("/containers/{identifiant}/stop",
          responses={200: {"description": "Conteneur arrêté"}, 404: {"description": "Conteneur non trouvé"}, 503: {"description": "Service indisponible"}, 401: {"description": "Token invalide"}, 403: {"description": "Accès refusé"}, 500: {"description": "Erreur interne du serveur"}, 409: {"description": "Le conteneur est déjà arrêté"}})
def stop_container(identifiant: str, authorization: str | None = Header(default=None, alias="Authorization") ):
    if not token_verifier.verify_token_valid(authorization):
        raise HTTPException(status_code=401, detail="Token invalide")
    if not token_verifier.verify_token_admin(authorization):
        raise HTTPException(status_code=403, detail="Accès refusé : le token fourni n'a pas les droits nécessaires pour arrêter un conteneur.")
    try:
        response = utils.stop_container(url, session, identifiant)
        netbox_client.stop_vm(response['name'])
        return response
    except DockerNoChangeError:
        raise HTTPException(status_code=409, detail=f"Le conteneur {identifiant} est déjà arrêté.")
    except DockerNotFoundError:
        raise HTTPException(status_code=404, detail="Conteneur non trouvé")
    except DockerConnectionError as e:
        raise HTTPException(status_code=503, detail=f"Impossible de se connecter à l'API Docker. Est ce que le service est démarré ? {str(e)}")
    except DockerRequestError as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors de l'arrêt du conteneur. {str(e)}")
    except NetBoxConnectionError as e:
        raise HTTPException(status_code=503, detail=f"Impossible de se connecter à NetBox. {str(e)}")
    except NetBoxNotFoundError as e:
        raise HTTPException(status_code=404, detail=f"VM associée au conteneur {identifiant} non trouvée dans NetBox. {str(e)}")

@app.post("/containers/{identifiant}/start",
          responses={200: {"description": "Conteneur démarré"}, 404: {"description": "Conteneur non trouvé"}, 503: {"description": "Service indisponible"}, 401: {"description": "Token invalide"}, 403: {"description": "Accès refusé"}, 500: {"description": "Erreur interne du serveur"}, 409: {"description": "Le conteneur est déjà démarré"}})
def start_container(identifiant: str, authorization: str | None = Header(default=None, alias="Authorization") ):
    if not token_verifier.verify_token_valid(authorization):
        raise HTTPException(status_code=401, detail="Token invalide")
    if not token_verifier.verify_token_admin(authorization):
        raise HTTPException(status_code=403, detail="Accès refusé : le token fourni n'a pas les droits nécessaires pour démarrer un conteneur.")
    try:
        response = utils.start_container(url, session, identifiant)
        netbox_client.start_vm(response['name'])
        return response
    except DockerNoChangeError:
        raise HTTPException(status_code=409, detail=f"Le conteneur {identifiant} est déjà démarré.")
    except DockerNotFoundError:
        raise HTTPException(status_code=404, detail="Conteneur non trouvé")
    except DockerConnectionError as e:
        raise HTTPException(status_code=503, detail=f"Impossible de se connecter à l'API Docker. Est ce que le service est démarré ? {str(e)}")
    except DockerRequestError as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors du démarrage du conteneur. {str(e)}")
    except NetBoxConnectionError as e:
        raise HTTPException(status_code=503, detail=f"Impossible de se connecter à NetBox. {str(e)}")
    except NetBoxNotFoundError as e:
        raise HTTPException(status_code=404, detail=f"VM associée au conteneur {identifiant} non trouvée dans NetBox. {str(e)}")

@app.delete("/containers/{identifiant}", status_code=204,
            responses={204: {"description": "Conteneur supprimé"}, 404: {"description": "Conteneur non trouvé"}, 503: {"description": "Service indisponible"}, 401: {"description": "Token invalide"}, 403: {"description": "Accès refusé"}, 500: {"description": "Erreur interne du serveur"}})
def remove_container(identifiant: str, authorization: str | None = Header(default=None, alias="Authorization") ):
    if not token_verifier.verify_token_valid(authorization):
        raise HTTPException(status_code=401, detail="Token invalide")
    if not token_verifier.verify_token_admin(authorization):
        raise HTTPException(status_code=403, detail="Accès refusé : le token fourni n'a pas les droits nécessaires pour supprimer un conteneur.")
    try:
        name = utils.get_container_by_id(url, session, identifiant)['Name'][1:]
        response = utils.remove_container(url, session, identifiant)
        netbox_client.delete_vm(name)
        return response
    except DockerNotFoundError:
        raise HTTPException(status_code=404, detail="Conteneur non trouvé")
    except DockerConnectionError as e:
        raise HTTPException(status_code=503, detail=f"Impossible de se connecter à l'API Docker. Est ce que le service est démarré ? {str(e)}")
    except DockerRequestError as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors de la suppression du conteneur. {str(e)}")
    except NetBoxConnectionError as e:
        raise HTTPException(status_code=503, detail=f"Impossible de se connecter à NetBox. {str(e)}")
    except NetBoxNotFoundError as e:
        raise HTTPException(status_code=404, detail=f"VM associée au conteneur {identifiant} non trouvée dans NetBox. {str(e)}")

@app.post("/webhooks/alerts", status_code=202,
          responses={202: {"description": "Alerte reçue et traitement en cours"}, 401: {"description": "Secret invalide"}, 404: {"description": "Conteneur non trouvé"}, 503: {"description": "Service indisponible"}, 500: {"description": "Erreur interne du serveur"}, 401: {"description": "Secret invalide"}, 404: {"description": "Conteneur non trouvé"}, 503: {"description": "Service indisponible"}, 500: {"description": "Erreur interne du serveur"}})
def receive_alert(alert: Alerte, secret: str | None = Header(default=None, alias="X-Webhook-Secret"), ):
    global remediations
    if not token_verifier.verify_webhook_secret(secret):
        raise HTTPException(status_code=401, detail="Secret invalide")
    try:
        container_id = utils.get_container_by_id(url, session, alert.container)['Id']
        response = utils.start_container(url, session, container_id)
        netbox_client.start_vm(response['name'])
        remediations += 1
        return response
    except DockerNotFoundError:
        raise HTTPException(status_code=404, detail="Conteneur non trouvé")
    except DockerConnectionError as e:
        raise HTTPException(status_code=503, detail=f"Impossible de se connecter à l'API Docker. Est ce que le service est démarré ? {str(e)}")
    except DockerRequestError as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors de la récupération des informations du conteneur. {str(e)}")
    except DockerNoChangeError:
        return {"detail": f"Le conteneur {alert.container} est déjà démarré."}
    except NetBoxConnectionError as e:
        raise HTTPException(status_code=503, detail=f"Impossible de se connecter à NetBox. {str(e)}")
    except NetBoxNotFoundError as e:
        raise HTTPException(status_code=404, detail=f"VM associée au conteneur {alert.container} non trouvée dans NetBox. {str(e)}")
    except NetBoxNoChangeError as e:
        return {"detail": f"La VM associée au conteneur {alert.container} est déjà active."}

@app.get("/metrics", status_code=200, response_class=PlainTextResponse)
def get_metrics():
    try:
        response = utils.get_metrics(url, session, remediations)
        response = "\n".join(response)
        return response
    except DockerConnectionError as e:
        raise HTTPException(status_code=503, detail=f"Impossible de se connecter à l'API Docker. Est ce que le service est démarré ? {str(e)}")
    except DockerRequestError as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors de la récupération des métriques. {str(e)}")