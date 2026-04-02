# neo4j_semantic_memory.py

from neo4j import GraphDatabase

class Neo4jSemanticMemory:
    def __init__(self, uri, user, password):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        self.driver.verify_connectivity()
        print(f"[Neo4j] Connected to Neo4j at {uri}")

    def close(self):
        self.driver.close()
        print("[Neo4j] Disconnected from Neo4j.")

    def create_lead_node(self, lead_id, properties=None):
        with self.driver.session() as session:
            query = (
                "MERGE (l:Lead {id: $lead_id}) "
                "ON CREATE SET l += $properties "
                "ON MATCH SET l += $properties "
                "RETURN l"
            )
            result = session.run(query, lead_id=lead_id, properties=properties or {})
            print(f"[Neo4j] Created/Updated Lead node: {lead_id}")
            return result.single()[0]

    def create_product_node(self, product_id, properties=None):
        with self.driver.session() as session:
            query = (
                "MERGE (p:Product {id: $product_id}) "
                "ON CREATE SET p += $properties "
                "ON MATCH SET p += $properties "
                "RETURN p"
            )
            result = session.run(query, product_id=product_id, properties=properties or {})
            print(f"[Neo4j] Created/Updated Product node: {product_id}")
            return result.single()[0]

    def create_interest_relationship(self, lead_id, product_id, strength=1):
        with self.driver.session() as session:
            query = (
                "MATCH (l:Lead {id: $lead_id}) "
                "MATCH (p:Product {id: $product_id}) "
                "MERGE (l)-[r:INTERESTED_IN]->(p) "
                "ON CREATE SET r.strength = $strength "
                "ON MATCH SET r.strength = r.strength + $strength " # Increase strength on multiple interests
                "RETURN l, r, p"
            )
            result = session.run(query, lead_id=lead_id, product_id=product_id, strength=strength)
            print(f"[Neo4j] Created/Updated INTERESTED_IN relationship between {lead_id} and {product_id}")
            return result.single()

    def get_lead_interests(self, lead_id):
        with self.driver.session() as session:
            query = (
                "MATCH (l:Lead {id: $lead_id})-[r:INTERESTED_IN]->(p:Product) "
                "RETURN p.id AS product_id, r.strength AS strength"
            )
            result = session.run(query, lead_id=lead_id)
            interests = [{ "product_id": record["product_id"], "strength": record["strength"] } for record in result]
            print(f"[Neo4j] Retrieved interests for lead {lead_id}: {interests}")
            return interests

    def get_related_products(self, product_id):
        with self.driver.session() as session:
            query = (
                "MATCH (p1:Product {id: $product_id})<-[:INTERESTED_IN]-(:Lead)-[:INTERESTED_IN]->(p2:Product) "
                "WHERE p1 <> p2 "
                "RETURN DISTINCT p2.id AS related_product_id"
            )
            result = session.run(query, product_id=product_id)
            related_products = [record["related_product_id"] for record in result]
            print(f"[Neo4j] Retrieved products related to {product_id}: {related_products}")
            return related_products

if __name__ == "__main__":
    # IMPORTANT: Ensure a Neo4j server is running.
    # Example using Docker:
    # docker run --name some-neo4j -p 7474:7474 -p 7687:7687 -e NEO4J_AUTH=neo4j/password -d neo4j

    import os
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD")
    if not password:
        raise ValueError("NEO4J_PASSWORD environment variable is required")

    sm = None
    try:
        sm = Neo4jSemanticMemory(uri, user, password)

        # Clear existing data for clean demonstration
        with sm.driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")
            print("\n--- Cleared existing Neo4j data ---")

        print("\n--- Creating nodes and relationships ---")
        sm.create_lead_node("lead_A", {"name": "Alice"})
        sm.create_lead_node("lead_B", {"name": "Bob"})
        sm.create_lead_node("lead_C", {"name": "Charlie"})

        sm.create_product_node("product_X", {"category": "Electronics"})
        sm.create_product_node("product_Y", {"category": "Books"})
        sm.create_product_node("product_Z", {"category": "Electronics"})

        sm.create_interest_relationship("lead_A", "product_X", 5)
        sm.create_interest_relationship("lead_A", "product_Y", 3)
        sm.create_interest_relationship("lead_B", "product_X", 4)
        sm.create_interest_relationship("lead_B", "product_Z", 6)
        sm.create_interest_relationship("lead_C", "product_Y", 7)
        sm.create_interest_relationship("lead_C", "product_Z", 2)
        sm.create_interest_relationship("lead_A", "product_X", 1) # Increase strength

        print("\n--- Querying semantic memory ---")
        sm.get_lead_interests("lead_A")
        sm.get_lead_interests("lead_B")

        sm.get_related_products("product_X")
        sm.get_related_products("product_Y")

    except Exception as e:
        print(f"An error occurred during execution: {e}")
    finally:
        if sm:
            sm.close()