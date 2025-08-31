import ssl

class MTLSConfig:
    def __init__(self, ca_cert_path: str, client_cert_path: str, client_key_path: str):
        self.ca_cert_path = ca_cert_path
        self.client_cert_path = client_cert_path
        self.client_key_path = client_key_path

    def create_ssl_context(self, purpose: str = "server") -> ssl.SSLContext:
        context = ssl.create_default_context(
            purpose=ssl.Purpose.CLIENT_AUTH if purpose == "server" else ssl.Purpose.SERVER_AUTH,
            cafile=self.ca_cert_path
        )
        context.load_cert_chain(self.client_cert_path, self.client_key_path)

        if purpose == "server":
            context.verify_mode = ssl.CERT_REQUIRED
            context.load_verify_locations(self.ca_cert_path)

        return context

    def get_grpc_credentials(self):
        # For gRPC, you'd typically load these into grpc.ssl_channel_credentials
        # and grpc.ssl_server_credentials
        with open(self.ca_cert_path, 'rb') as f:
            root_certificates = f.read()
        with open(self.client_key_path, 'rb') as f:
            private_key = f.read()
        with open(self.client_cert_path, 'rb') as f:
            certificate_chain = f.read()

        return root_certificates, private_key, certificate_chain

# Example Usage (conceptual for gRPC server/client):
# from mtls_config import MTLSConfig
# import grpc

# # Assuming you have these files generated
# ca_cert = "./certs/ca.crt"
# server_cert = "./certs/server.crt"
# server_key = "./certs/server.key"
# client_cert = "./certs/client.crt"
# client_key = "./certs/client.key"

# # Server side
# server_mtls_config = MTLSConfig(ca_cert, server_cert, server_key)
# server_credentials = grpc.ssl_server_credentials(
#     private_key_and_certificate_chain=[(server_mtls_config.get_grpc_credentials()[1], server_mtls_config.get_grpc_credentials()[2])],
#     root_certificates=server_mtls_config.get_grpc_credentials()[0],
#     require_client_auth=True
# )
# # Add server_credentials to your gRPC server

# # Client side
# client_mtls_config = MTLSConfig(ca_cert, client_cert, client_key)
# client_credentials = grpc.ssl_channel_credentials(
#     root_certificates=client_mtls_config.get_grpc_credentials()[0],
#     private_key=client_mtls_config.get_grpc_credentials()[1],
#     certificate_chain=client_mtls_config.get_grpc_credentials()[2]
# )
# # Use client_credentials when creating your gRPC channel