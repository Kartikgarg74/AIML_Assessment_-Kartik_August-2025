class RBACPolicy:
    def __init__(self):
        self.roles = {
            "admin": {
                "permissions": [
                    "campaigns:read", "campaigns:write",
                    "leads:read", "leads:write",
                    "analytics:read",
                    "consolidate"
                ]
            },
            "campaign_manager": {
                "permissions": [
                    "campaigns:read", "campaigns:write",
                    "analytics:read"
                ]
            },
            "lead_analyst": {
                "permissions": [
                    "leads:read",
                    "analytics:read"
                ]
            },
            "data_scientist": {
                "permissions": [
                    "leads:read",
                    "analytics:read",
                    "consolidate"
                ]
            }
        }

    def has_permission(self, role: str, permission: str) -> bool:
        if role not in self.roles:
            return False
        return permission in self.roles[role]["permissions"]

    def get_user_roles(self, user_claims: dict) -> list:
        # This is a placeholder. In a real system, roles would come from
        # the IDP claims (e.g., 'realm_access.roles' or 'resource_access.your-client.roles')
        # For demonstration, we'll assume a 'roles' claim exists.
        return user_claims.get('roles', [])

    def authorize(self, user_claims: dict, required_permission: str) -> bool:
        user_roles = self.get_user_roles(user_claims)
        for role in user_roles:
            if self.has_permission(role, required_permission):
                return True
        return False

# Example Usage:
# policy = RBACPolicy()

# # Simulate user claims from a decoded JWT
# admin_claims = {"preferred_username": "admin_user", "roles": ["admin"]}
# campaign_manager_claims = {"preferred_username": "campaign_user", "roles": ["campaign_manager"]}
# lead_analyst_claims = {"preferred_username": "lead_user", "roles": ["lead_analyst"]}
# regular_user_claims = {"preferred_username": "regular_user", "roles": ["user"]}

# print(f"Admin can write campaigns: {policy.authorize(admin_claims, 'campaigns:write')}")
# print(f"Campaign Manager can write leads: {policy.authorize(campaign_manager_claims, 'leads:write')}")
# print(f"Lead Analyst can read leads: {policy.authorize(lead_analyst_claims, 'leads:read')}")
# print(f"Regular user can read analytics: {policy.authorize(regular_user_claims, 'analytics:read')}")