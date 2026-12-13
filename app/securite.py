class TokenVerifier:
    def __init__(self, read_token: str, admin_token: str, webhook_secret: str):
        self.read_token = read_token
        self.admin_token = admin_token
        self.webhook_secret = webhook_secret

    def get_token_from_header(self, authorization_header: str) -> str:
        if not authorization_header:
            raise ValueError("Le header Authorization est manquant.")
    
        parts = authorization_header.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            raise ValueError("Le header Authorization doit être au format 'Bearer <token>'.")
    
        return parts[1]
    
    
    def verify_token_valid(self, authorization_header: str) -> bool:
        try:
            token = self.get_token_from_header(authorization_header)
            if token == self.read_token or token == self.admin_token:
                return True
        except ValueError:
            return False
    def verify_token_admin(self, authorization_header: str) -> bool:
        try:
            token = self.get_token_from_header(authorization_header)
            if token == self.admin_token:
                return True
        except ValueError:
            return False

    def verify_webhook_secret(self, secret: str) -> bool:
        try:
            if secret == self.webhook_secret:
                return True
        except ValueError:
            return False