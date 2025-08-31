from functools import wraps
from flask import request, jsonify
from auth_middleware import AuthMiddleware
from rbac_policy import RBACPolicy

class RBACMiddleware:
    def __init__(self, auth_middleware: AuthMiddleware, rbac_policy: RBACPolicy):
        self.auth_middleware = auth_middleware
        self.rbac_policy = rbac_policy

    def require_permission(self, required_permission: str):
        def decorator(f):
            @wraps(f)
            @self.auth_middleware.require_auth
            def decorated_function(*args, **kwargs):
                user_claims = request.user # User claims attached by AuthMiddleware
                if not self.rbac_policy.authorize(user_claims, required_permission):
                    return jsonify({'message': 'Permission denied'}), 403
                return f(*args, **kwargs)
            return decorated_function
        return decorator

# Example Usage (assuming a Flask app and existing AuthMiddleware setup)
# from flask import Flask
# from auth_middleware import AuthMiddleware
# from rbac_policy import RBACPolicy

# app = Flask(__name__)

# # Load OAuth config (e.g., from oauth2.yaml)
# oauth_config = {
#     "issuer_url": "http://localhost:8080/realms/master", # Example Keycloak URL
#     "client_id": "my-client",
#     "scopes": []
# }
# auth_middleware = AuthMiddleware(oauth_config)
# rbac_policy = RBACPolicy()
# rbac_middleware = RBACMiddleware(auth_middleware, rbac_policy)

# @app.route('/admin_dashboard')
# @rbac_middleware.require_permission('campaigns:write') # Example: only admins can write campaigns
# def admin_dashboard():
#     return jsonify({'message': 'Welcome to the admin dashboard!'})

# @app.route('/view_leads')
# @rbac_middleware.require_permission('leads:read') # Example: campaign managers and lead analysts can read leads
# def view_leads():
#     return jsonify({'message': 'Here are the leads.'})

# if __name__ == '__main__':
#     app.run(debug=True)