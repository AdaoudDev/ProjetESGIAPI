import sys
import requests
import dotenv
import os
from app.models import ConteneurACreer

class DockerConnectionError(Exception):
    pass


class DockerRequestError(Exception):
    pass

class DockerAlreadyExistsError(Exception):
    pass

class DockerNotFoundError(Exception):
    pass

class DockerNoChangeError(Exception):
    pass

dotenv.load_dotenv()

label = os.environ.get("CONTAINER_LABEL", "adminapi.managed")

def format_containers(containers):
    formatted_containers = []
    for container in containers:
        container_id = container.get("Id", "Unknown")
        nom = container.get("Names", ["/Unknown"])[0][1:]
        image = container.get("Image", "Unknown")
        state = container.get("State", "Unknown")
        formatted_containers.append({
            "id": container_id,
            "name": nom,
            "image": image,
            "state": state
        })
    return formatted_containers

def get_containers(url, session):
    # only adminapi.managed=true
    try:
        response = session.get(f"{url}/containers/json?all=true", timeout=10)
        response.raise_for_status()
    except requests.ConnectionError:
        raise DockerConnectionError(f"Impossible de se connecter à l'API Docker à l'URL : {url}")
    except requests.exceptions.RequestException as e:
        raise DockerRequestError(f"Erreur lors de la récupération des conteneurs : {e}")
    response = [container for container in response.json() if container.get("Labels", {}).get(label) == "true"]
    return response

def format_container_details(container):
    container_id = container.get("Id", "Unknown")
    nom = container.get("Name", "/Unknown")[1:]
    image = container.get("Config", {}).get("Image", "Unknown")
    state = container.get("State", {}).get("Status", "Unknown")
    return {
        "id": container_id,
        "name": nom,
        "image": image,
        "state": state
    }

def get_container_by_id(url, session, container_id):
    try:
        response = session.get(f"{url}/containers/{container_id}/json", timeout=10)
        response.raise_for_status()
        response = response.json()

        if response.get("Config", {}).get("Labels", {}).get(label) != "true":
            raise DockerNotFoundError(f"Conteneur {container_id} non trouvé ou non géré par l'API.")
        return response
    
    except requests.ConnectionError:
        raise DockerConnectionError(f"Impossible de se connecter à l'API Docker à l'URL : {url}")
    
    except requests.exceptions.RequestException as e:
        if e.response is not None and e.response.status_code == 404:
            raise DockerNotFoundError(f"Conteneur {container_id} non trouvé.")
        else:
            raise DockerRequestError(f"Erreur lors de la récupération du conteneur {container_id} : {e}")

def get_formatted_container_by_id(url, session, container_id):
    container = get_container_by_id(url, session, container_id)
    return format_container_details(container)

def verify_container_label_by_id(url, session, container_id):
    try:
        response = session.get(f"{url}/containers/{container_id}/json", timeout=10)
        response.raise_for_status()
        response = response.json()

        if response.get("Config", {}).get("Labels", {}).get(label) != "true":
            raise DockerNotFoundError(f"Conteneur {container_id} non trouvé ou non géré par l'API.")
        return True
    
    except requests.ConnectionError:
        raise DockerConnectionError(f"Impossible de se connecter à l'API Docker à l'URL : {url}")
    
    except requests.exceptions.RequestException as e:
        if e.response is not None and e.response.status_code == 404:
            raise DockerNotFoundError(f"Conteneur {container_id} non trouvé.")
        else:
            raise DockerRequestError(f"Erreur lors de la récupération du conteneur {container_id} : {e}")

def create_container(url, session, container_data: ConteneurACreer):
    try:
        container_data_dict = {
            "name": container_data.name,
            "Image": container_data.image,
            "Labels": {
                label: "true"
            }
        }
        response = session.post(f"{url}/containers/create?name={container_data.name}", json=container_data_dict, timeout=10)
        response.raise_for_status()
        id = response.json().get("Id")
        if id is None:
            raise DockerRequestError("Erreur lors de la création du conteneur : ID manquant dans la réponse.")
        # Start the container
        start_response = session.post(f"{url}/containers/{id}/start", timeout=10)
        start_response.raise_for_status()
        return get_formatted_container_by_id(url, session, id)
    
    except requests.ConnectionError:
        raise DockerConnectionError(f"Impossible de se connecter à l'API Docker à l'URL : {url}")
    
    except requests.exceptions.RequestException as e:
        if e.response is not None and e.response.status_code == 409:
            raise DockerAlreadyExistsError(f"Conteneur déjà existant.")
        else:
            raise DockerRequestError(f"Erreur lors de la création du conteneur : {e}")

def stop_container(url, session, container_id):
    verify_container_label_by_id(url, session, container_id)
    try:
        response = session.post(f"{url}/containers/{container_id}/stop", timeout=10)
        response.raise_for_status()
        if response.status_code == 304:
            raise DockerNoChangeError(f"Le conteneur {container_id} est déjà arrêté.")
        return get_formatted_container_by_id(url, session, container_id)
    
    except requests.ConnectionError:
        raise DockerConnectionError(f"Impossible de se connecter à l'API Docker à l'URL : {url}")
    
    except requests.exceptions.RequestException as e:
        if e.response is not None and e.response.status_code == 404:
            raise DockerNotFoundError(f"Conteneur {container_id} non trouvé.")
        else:
            raise DockerRequestError(f"Erreur lors de l'arrêt du conteneur {container_id} : {e}")

def start_container(url, session, container_id):
    verify_container_label_by_id(url, session, container_id)
    try:
        response = session.post(f"{url}/containers/{container_id}/start", timeout=10)
        response.raise_for_status()
        if response.status_code == 304:
            raise DockerNoChangeError(f"Le conteneur {container_id} est déjà démarré.")
        return get_formatted_container_by_id(url, session, container_id)
    
    except requests.ConnectionError:
        raise DockerConnectionError(f"Impossible de se connecter à l'API Docker à l'URL : {url}")
    
    except requests.exceptions.RequestException as e:
        if e.response is not None and e.response.status_code == 404:
            raise DockerNotFoundError(f"Conteneur {container_id} non trouvé.")
        else:
            raise DockerRequestError(f"Erreur lors du démarrage du conteneur {container_id} : {e}")

def remove_container(url, session, container_id):
    verify_container_label_by_id(url, session, container_id)
    try:
        response = session.delete(f"{url}/containers/{container_id}?force=true", timeout=10)
        response.raise_for_status()
        if response.status_code == 204:
            return True
        else:
            raise DockerRequestError(f"Erreur lors de la suppression du conteneur {container_id} : {response.status_code}")
    
    except requests.ConnectionError:
        raise DockerConnectionError(f"Impossible de se connecter à l'API Docker à l'URL : {url}")
    
    except requests.exceptions.RequestException as e:
        if e.response is not None and e.response.status_code == 404:
            raise DockerNotFoundError(f"Conteneur {container_id} non trouvé.")
        else:
            raise DockerRequestError(f"Erreur lors de la suppression du conteneur {container_id} : {e}")

def get_metrics(url, session, remediations):
    try:
        response = session.get(f"{url}/containers/json?all=true", timeout=10)
        response.raise_for_status()
        containers = response.json()
        metrics = [
            "# HELP adminapi_containers Nombre de conteneurs gérés, par état.",
            "# TYPE adminapi_containers gauge",
            "adminapi_containers{state=\"running\"} " + str(sum(1 for c in containers if c.get("State") == "running" and c.get("Labels", {}).get(label) == "true")),
            "adminapi_containers{state=\"exited\"} " + str(sum(1 for c in containers if c.get("State") == "exited" and c.get("Labels", {}).get(label) == "true")),
            "# HELP adminapi_remediations_total Redémarrages déclenchés par une alerte.",
            "# TYPE adminapi_remediations_total counter",
            "adminapi_remediations_total " + str(remediations),
        ]
        
        return metrics
    
    except requests.ConnectionError:
        raise DockerConnectionError(f"Impossible de se connecter à l'API Docker à l'URL : {url}")
    
    except requests.exceptions.RequestException as e:
        raise DockerRequestError(f"Erreur lors de la récupération des métriques : {e}")
