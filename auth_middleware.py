import jwt
import requests
from functools import wraps
from flask import request, jsonify

class AuthMiddleware:
    def __init__(self, oauth_config):
        self.oauth_config = oauth_config
        self.jwks_client = self._get_jwks_client()

    def _get_jwks_client(self):
        # In a real application, you'd use a proper JWKS client library
        # that handles caching and rotation. This is a simplified example.
        jwks_uri = f"{self.oauth_config['issuer_url']}/.well-known/jwks.json"
        response = requests.get(jwks_uri)
        response.raise_for_status()
        return response.json()

    def validate_token(self, token):
        try:
            # Again, a real library would handle this more robustly
            header = jwt.get_unverified_header(token)
            kid = header['kid']
            key = next(k for k in self.jwks_client['keys'] if k['kid'] == kid)
            public_key = jwt.algorithms.RSAAlgorithm.from_jwk(key)

            decoded_token = jwt.decode(
                token,
                public_key,
                algorithms=["RS256"],
                audience=self.oauth_config['client_id'],
                issuer=self.oauth_config['issuer_url']
            )
            return decoded_token
        except Exception as e:
            print(f"Token validation failed: {e}")
            return None

    def require_auth(self, f):
        @wraps(f)
        def decorated(*args, **kwargs):
            auth_header = request.headers.get('Authorization')
            if not auth_header or not auth_header.startswith('Bearer '):
                return jsonify({'message': 'Authorization token is missing or invalid'}), 401

            token = auth_header.split(' ')[1]
            decoded_token = self.validate_token(token)

            if not decoded_token:
                return jsonify({'message': 'Invalid or expired token'}), 401

            request.user = decoded_token # Attach user info to request context
            return f(*args, **kwargs)
        return decorated

# Example Usage (assuming a Flask app)
# from flask import Flask
# app = Flask(__name__)

# # Load OAuth config (e.g., from oauth2.yaml)
# oauth_config = {
#     "issuer_url": "http://localhost:8080/realms/master", # Example Keycloak URL
#     "client_id": "my-client",
#     "scopes": []
# }
# auth_middleware = AuthMiddleware(oauth_config)

# @app.route('/protected')
# @auth_middleware.require_auth
# def protected_route():
#     return jsonify({'message': f'Hello, {request.user["preferred_username"]}! You are authorized.'})

# if __name__ == '__main__':
#     app.run(debug=True)