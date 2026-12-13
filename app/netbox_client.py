import dotenv
import os
import requests

class NetBoxNotFoundError(Exception):
    pass
class NetBoxConnectionError(Exception):
    pass
class NetBoxNoChangeError(Exception):
    pass

class NetBoxClient:
    def __init__(self):
        dotenv.load_dotenv()
        self.netbox_url = os.environ.get("NETBOX_URL")
        if self.netbox_url is None:
            raise NetBoxConnectionError("L'URL de NetBox n'est pas définie dans les variables d'environnement.")
        self.netbox_token = os.environ.get("NETBOX_TOKEN")
        if self.netbox_token is None:
            raise NetBoxConnectionError("Le token d'accès à NetBox n'est pas défini dans les variables d'environnement.")
        self.cluster_name = os.environ.get("CLUSTER_NAME", "docker-local")

        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Token {self.netbox_token}"
        })
        self.cluster_id = None

    def find_local_cluster_id(self):
        if self.cluster_id is not None:
            return self.cluster_id
        try:
            response = self.session.get(f"{self.netbox_url}/api/virtualization/clusters/?name={self.cluster_name}", timeout=10)
            response.raise_for_status()
        except requests.RequestException as e:
            raise NetBoxConnectionError(f"Erreur de connexion à NetBox : {e}")

        clusters = response.json().get("results", [])
        if not clusters:
            raise NetBoxNotFoundError(f"Aucun cluster trouvé avec le nom '{self.cluster_name}'.")
        self.cluster_id = clusters[0].get("id")
        return self.cluster_id

    def create_vm(self, name):
        cluster_id = self.find_local_cluster_id()
        if cluster_id is None:
            raise NetBoxNotFoundError(f"Cluster '{self.cluster_name}' non trouvé dans NetBox.")

        payload = {
            "name": name,
            "cluster": cluster_id,
            "status": "active",
        }
        response = self.session.post(f"{self.netbox_url}/api/virtualization/virtual-machines/", json=payload, timeout=10)
        response.raise_for_status()
        return response.json()

    def get_vm_id_by_name(self, name):
        cluster_id = self.find_local_cluster_id()
        if cluster_id is None:
            raise NetBoxNotFoundError(f"Cluster '{self.cluster_name}' non trouvé dans NetBox.")

        try:
            response = self.session.get(f"{self.netbox_url}/api/virtualization/virtual-machines/?name={name}&cluster_id={cluster_id}", timeout=10)
            response.raise_for_status()
        except requests.RequestException as e:
            raise NetBoxConnectionError(f"Erreur lors de la récupération des VMs depuis NetBox : {e}")

        vms = response.json().get("results", [])
        if not vms:
            return None
        return vms[0].get("id")

    def stop_vm(self, vm_name):
        vm_id = self.get_vm_id_by_name(vm_name)
        if vm_id is None:
            self.create_vm(vm_name)
            vm_id = self.get_vm_id_by_name(vm_name)
        if vm_id is None:
            raise NetBoxNotFoundError(f"VM '{vm_name}' non trouvée dans NetBox.")
        payload = {
            "status": "offline",
        }
        response = self.session.patch(f"{self.netbox_url}/api/virtualization/virtual-machines/{vm_id}/", json=payload, timeout=10)
        response.raise_for_status()
        if response.status_code == 304:
            raise NetBoxNoChangeError(f"La VM '{vm_name}' est déjà arrêtée.")
        return response.json()
    def start_vm(self, vm_name):
        vm_id = self.get_vm_id_by_name(vm_name)
        if vm_id is None:
            self.create_vm(vm_name)
            vm_id = self.get_vm_id_by_name(vm_name)
            if vm_id is None:
                raise NetBoxNotFoundError(f"VM '{vm_name}' non trouvée dans NetBox.")
        
        payload = {
            "status": "active",
        }
        response = self.session.patch(f"{self.netbox_url}/api/virtualization/virtual-machines/{vm_id}/", json=payload, timeout=10)
        response.raise_for_status()
        return response.json()
    def delete_vm(self, vm_name):
        vm_id = self.get_vm_id_by_name(vm_name)
        if vm_id is None:
            raise NetBoxNotFoundError(f"VM '{vm_name}' non trouvée dans NetBox.")
        response = self.session.delete(f"{self.netbox_url}/api/virtualization/virtual-machines/{vm_id}/", timeout=10)
        response.raise_for_status()
        return {"detail": f"VM '{vm_name}' supprimée avec succès."}