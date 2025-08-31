import ssl

class TLSConfig:
    def __init__(self, cert_path: str, key_path: str, ca_cert_path: str = None):
        self.cert_path = cert_path
        self.key_path = key_path
        self.ca_cert_path = ca_cert_path

    def create_ssl_context(self, purpose: str = "server") -> ssl.SSLContext:
        context = ssl.create_default_context(purpose=ssl.Purpose.SERVER_AUTH if purpose == "server" else ssl.Purpose.CLIENT_AUTH)
        context.load_cert_chain(self.cert_path, self.key_path)

        if self.ca_cert_path:
            context.load_verify_locations(self.ca_cert_path)
            if purpose == "server":
                context.verify_mode = ssl.CERT_OPTIONAL # For client certificate verification if needed
            else:
                context.verify_mode = ssl.CERT_REQUIRED # For server certificate verification

        return context

# Example Usage (conceptual for a web server or client):
# from tls_config import TLSConfig

# # Assuming you have these files generated
# server_cert = "./certs/server.crt"
# server_key = "./certs/server.key"
# client_ca_cert = "./certs/client_ca.crt" # If you want to verify client certs

# # Server side (e.g., for an HTTPS server)
# server_tls_config = TLSConfig(server_cert, server_key, client_ca_cert)
# server_ssl_context = server_tls_config.create_ssl_context(purpose="server")

# # Client side (e.g., for an HTTPS client making requests)
# client_cert = "./certs/client.crt"
# client_key = "./certs/client.key"
# server_ca_cert = "./certs/server_ca.crt" # To verify the server's certificate

# client_tls_config = TLSConfig(client_cert, client_key, server_ca_cert)
# client_ssl_context = client_tls_config.create_ssl_context(purpose="client")

# # You would then pass these contexts to your server/client libraries