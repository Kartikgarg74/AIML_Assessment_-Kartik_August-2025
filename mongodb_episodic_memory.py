# mongodb_episodic_memory.py

from pymongo import MongoClient
from pymongo.errors import ConnectionFailure

class MongoDBEpisodicMemory:
    def __init__(self, host='localhost', port=27017, db_name='episodic_memory_db'):
        self.host = host
        self.port = port
        self.db_name = db_name
        self.client = None
        self.db = None
        self.collection = None

    def connect(self):
        try:
            # In a real scenario, this would connect to a MongoDB replica set
            self.client = MongoClient(self.host, self.port)
            self.client.admin.command('ping') # Test connection
            self.db = self.client[self.db_name]
            self.collection = self.db['episodes']
            print(f"[MongoDB] Connected to MongoDB at {self.host}:{self.port}, database '{self.db_name}'")
            self._create_indexes()
        except ConnectionFailure as e:
            print(f"[MongoDB] Error connecting to MongoDB: {e}")
            self.client = None
            self.db = None
            self.collection = None

    def disconnect(self):
        if self.client:
            self.client.close()
            print("[MongoDB] Disconnected from MongoDB.")

    def _create_indexes(self):
        if self.collection:
            self.collection.create_index("scenario")
            self.collection.create_index("outcome_score")
            print("[MongoDB] Indexes created for 'scenario' and 'outcome_score'.")

    def store_episode(self, episode_data):
        if not self.collection:
            print("[MongoDB] Not connected to database. Cannot store episode.")
            return None
        try:
            result = self.collection.insert_one(episode_data)
            print(f"[MongoDB] Stored episode with ID: {result.inserted_id}")
            return result.inserted_id
        except Exception as e:
            print(f"[MongoDB] Error storing episode: {e}")
            return None

    def find_episodes(self, query=None):
        if not self.collection:
            print("[MongoDB] Not connected to database. Cannot find episodes.")
            return []
        try:
            return list(self.collection.find(query or {}))
        except Exception as e:
            print(f"[MongoDB] Error finding episodes: {e}")
            return []

    def aggregate_patterns(self, pipeline):
        if not self.collection:
            print("[MongoDB] Not connected to database. Cannot aggregate patterns.")
            return []
        try:
            return list(self.collection.aggregate(pipeline))
        except Exception as e:
            print(f"[MongoDB] Error aggregating patterns: {e}")
            return []

if __name__ == "__main__":
    # IMPORTANT: Ensure a MongoDB server is running.
    # Example using Docker:
    # docker run --name some-mongo -p 27017:27017 -d mongo

    em = MongoDBEpisodicMemory()

    try:
        em.connect()
        if em.collection:
            # Clear existing data for clean demonstration
            em.collection.delete_many({})
            print("\n--- Storing episodes ---")
            episode_1 = {
                "lead_id": "lead_001",
                "scenario": "product_inquiry",
                "interaction_type": "chat",
                "outcome": "converted",
                "outcome_score": 0.9,
                "timestamp": "2024-01-15T10:00:00Z",
                "details": {"product": "X", "duration": "10min"}
            }
            episode_2 = {
                "lead_id": "lead_002",
                "scenario": "support_request",
                "interaction_type": "email",
                "outcome": "resolved",
                "outcome_score": 0.7,
                "timestamp": "2024-01-15T11:00:00Z",
                "details": {"issue": "login", "resolution_time": "2h"}
            }
            episode_3 = {
                "lead_id": "lead_001",
                "scenario": "product_inquiry",
                "interaction_type": "call",
                "outcome": "converted",
                "outcome_score": 0.95,
                "timestamp": "2024-01-16T09:00:00Z",
                "details": {"product": "X", "duration": "15min"}
            }
            episode_4 = {
                "lead_id": "lead_003",
                "scenario": "product_inquiry",
                "interaction_type": "chat",
                "outcome": "abandoned",
                "outcome_score": 0.2,
                "timestamp": "2024-01-16T14:00:00Z",
                "details": {"product": "Y", "duration": "5min"}
            }

            em.store_episode(episode_1)
            em.store_episode(episode_2)
            em.store_episode(episode_3)
            em.store_episode(episode_4)

            print("\n--- Finding episodes ---")
            print("All episodes:")
            for ep in em.find_episodes():
                print(ep)

            print("\nEpisodes for lead_001:")
            for ep in em.find_episodes({"lead_id": "lead_001"}):
                print(ep)

            print("\n--- Aggregating patterns (e.g., average outcome score per scenario) ---")
            pipeline = [
                {"$group": {
                    "_id": "$scenario",
                    "average_outcome_score": {"$avg": "$outcome_score"},
                    "count": {"$sum": 1}
                }},
                {"$sort": {"average_outcome_score": -1}}
            ]
            aggregated_results = em.aggregate_patterns(pipeline)
            for res in aggregated_results:
                print(res)

            print("\n--- Aggregating patterns (e.g., count of outcomes) ---")
            pipeline_outcome_count = [
                {"$group": {
                    "_id": "$outcome",
                    "count": {"$sum": 1}
                }},
                {"$sort": {"count": -1}}
            ]
            outcome_counts = em.aggregate_patterns(pipeline_outcome_count)
            for res in outcome_counts:
                print(res)

    except Exception as e:
        print(f"An error occurred during execution: {e}")
    finally:
        em.disconnect()