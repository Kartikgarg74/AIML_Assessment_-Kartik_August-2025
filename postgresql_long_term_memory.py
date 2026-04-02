# postgresql_long_term_memory.py

import os
import psycopg2
from psycopg2 import Error

class PostgreSQLLongTermMemory:
    def __init__(self, dbname, user, password, host='localhost', port=5432):
        self.dbname = dbname
        self.user = user
        self.password = password
        self.host = host
        self.port = port
        self.conn = None

    async def connect(self):
        try:
            self.conn = psycopg2.connect(
                dbname=self.dbname,
                user=self.user,
                password=self.password,
                host=self.host,
                port=self.port
            )
            self.conn.autocommit = True # For DDL statements
            print(f"[PostgreSQL] Connected to PostgreSQL database '{self.dbname}'")
        except Error as e:
            print(f"[PostgreSQL] Error connecting to PostgreSQL: {e}")
            self.conn = None

    async def disconnect(self):
        if self.conn:
            self.conn.close()
            print("[PostgreSQL] Disconnected from PostgreSQL.")

    async def create_schema_and_table(self):
        if not self.conn:
            print("[PostgreSQL] Not connected to database. Cannot create schema/table.")
            return
        try:
            cursor = self.conn.cursor()
            # Create table with partitioning by region (simplified for demonstration)
            # In a real scenario, you'd use declarative partitioning or a more complex scheme
            create_table_query = """
            CREATE TABLE IF NOT EXISTS memory_long_term (
                lead_id VARCHAR(255) PRIMARY KEY,
                preferences_json JSONB,
                rfm_score INT,
                region VARCHAR(50),
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
            cursor.execute(create_table_query)
            print("[PostgreSQL] Table 'memory_long_term' created or already exists.")

            # Create indexes
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_lead_id ON memory_long_term (lead_id);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_preferences_json ON memory_long_term USING GIN (preferences_json);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_rfm_score ON memory_long_term (rfm_score);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_region ON memory_long_term (region);")

            # Create tables and indexes for Campaign Optimization Agent
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS campaign_daily (
                campaign_id VARCHAR(255) NOT NULL,
                date DATE NOT NULL,
                spend DECIMAL(10, 2),
                impressions INT,
                clicks INT,
                PRIMARY KEY (campaign_id, date)
            );
            """)
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_campaign_daily_campaign_id ON campaign_daily (campaign_id);")

            cursor.execute("""
            CREATE TABLE IF NOT EXISTS conversions (
                conversion_id VARCHAR(255) PRIMARY KEY,
                campaign_id VARCHAR(255) NOT NULL,
                value DECIMAL(10, 2),
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """)
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_conversions_campaign_id ON conversions (campaign_id);")

            # Create tables and indexes for Engagement Agent
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS ab_variants (
                variant_id VARCHAR(255) PRIMARY KEY,
                campaign_id VARCHAR(255) NOT NULL,
                description TEXT
            );
            """)
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_ab_variants_campaign_id ON ab_variants (campaign_id);")

            cursor.execute("""
            CREATE TABLE IF NOT EXISTS leads (
                lead_id VARCHAR(255) PRIMARY KEY,
                rfm_score DECIMAL(5, 2),
                other_data JSONB
            );
            """)
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_leads_lead_id ON leads (lead_id);")

            print("[PostgreSQL] All necessary tables and indexes created or already exist.")

            cursor.close()
        except Error as e:
            print(f"[PostgreSQL] Error creating schema/table: {e}")

    async def insert_or_update_memory(self, lead_id, preferences_json, rfm_score, region):
        if not self.conn:
            print("[PostgreSQL] Not connected to database. Cannot insert/update.")
            return
        try:
            cursor = self.conn.cursor()
            insert_update_query = """
            INSERT INTO memory_long_term (lead_id, preferences_json, rfm_score, region)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (lead_id) DO UPDATE SET
                preferences_json = EXCLUDED.preferences_json,
                rfm_score = EXCLUDED.rfm_score,
                region = EXCLUDED.region,
                last_updated = CURRENT_TIMESTAMP;
            """
            cursor.execute(insert_update_query, (lead_id, json.dumps(preferences_json), rfm_score, region))
            print(f"[PostgreSQL] Inserted/Updated memory for lead {lead_id}.")
            cursor.close()
        except Error as e:
            print(f"[PostgreSQL] Error inserting/updating memory: {e}")

    async def get_memory(self, lead_id):
        if not self.conn:
            print("[PostgreSQL] Not connected to database. Cannot retrieve.")
            return None
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT lead_id, preferences_json, rfm_score, region, last_updated FROM memory_long_term WHERE lead_id = %s;", (lead_id,))
            record = cursor.fetchone()
            cursor.close()
            if record:
                print(f"[PostgreSQL] Retrieved memory for lead {lead_id}.")
                return {
                    "lead_id": record[0],
                    "preferences_json": record[1],
                    "rfm_score": record[2],
                    "region": record[3],
                    "last_updated": record[4]
                }
            print(f"[PostgreSQL] No memory found for lead {lead_id}.")
            return None
        except Error as e:
            print(f"[PostgreSQL] Error retrieving memory: {e}")
            return None

    async def fetch_leads(self):
        if not self.conn:
            print("[PostgreSQL] Not connected to database. Cannot fetch leads.")
            return {}
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT lead_id, rfm_score, other_data FROM leads;")
            leads = cursor.fetchall()
            cursor.close()
            return {lead[0]: {'lead_score': lead[1], 'other_data': lead[2]} for lead in leads}
        except Error as e:
            print(f"[PostgreSQL] Error fetching leads: {e}")
            return {}

    async def fetch_segments(self):
        # This is a placeholder. In a real scenario, segments might be derived
        # from lead data or stored in a separate table.
        print("[PostgreSQL] Fetching segments (placeholder).")
        return {
            'L0000001': 'High_Value_Customer',
            'L0000002': 'New_Prospect',
            'L0000003': 'Churn_Risk'
        }

    async def fetch_conversations(self):
        # This is a placeholder. In a real scenario, conversations would be fetched
        # from a dedicated conversations table.
        print("[PostgreSQL] Fetching conversations (placeholder).")
        return {
            'C0000001': {'lead_id': 'L0000001'}
        }

if __name__ == "__main__":
    # IMPORTANT: Ensure a PostgreSQL server is running and you have a database and user configured.
    # Example using Docker:
    # docker run --name some-postgres -e POSTGRES_PASSWORD=mysecretpassword -p 5432:5432 -d postgres
    # Then connect to create a database and user, or use the default 'postgres' database and user.
    # For this example, we assume a database 'marketing_db' and user 'marketing_user' with password 'password'.
    
    # You might need to create the database and user manually if they don't exist:
    # psql -U postgres
    # CREATE DATABASE marketing_db;
    # CREATE USER marketing_user WITH PASSWORD 'password';
    # GRANT ALL PRIVILEGES ON DATABASE marketing_db TO marketing_user;

    db_config = {
        "dbname": os.getenv("PG_DBNAME", "marketing_db"),
        "user": os.getenv("PG_USER", "marketing_user"),
        "password": os.getenv("PG_PASSWORD"),
        "host": os.getenv("PG_HOST", "localhost"),
        "port": int(os.getenv("PG_PORT", "5432"))
    }
    if not db_config["password"]:
        raise ValueError("PG_PASSWORD environment variable is required")

    ltm = PostgreSQLLongTermMemory(**db_config)

    try:
        ltm.connect()
        if ltm.conn:
            ltm.create_schema_and_table()

            # Test insertion
            lead_id_1 = "lead_001"
            preferences_1 = {"product_interest": ["A", "B"], "communication_pref": "email"}
            ltm.insert_or_update_memory(lead_id_1, preferences_1, 850, "North")

            # Test retrieval
            retrieved_memory = ltm.get_memory(lead_id_1)
            print(f"Retrieved: {retrieved_memory}")

            # Test update
            preferences_1_updated = {"product_interest": ["A", "C"], "communication_pref": "sms"}
            ltm.insert_or_update_memory(lead_id_1, preferences_1_updated, 900, "North")
            retrieved_memory_updated = ltm.get_memory(lead_id_1)
            print(f"Updated: {retrieved_memory_updated}")

            # Test new insertion
            lead_id_2 = "lead_002"
            preferences_2 = {"product_interest": ["D"], "communication_pref": "phone"}
            ltm.insert_or_update_memory(lead_id_2, preferences_2, 700, "South")
            retrieved_memory_2 = ltm.get_memory(lead_id_2)
            print(f"Retrieved: {retrieved_memory_2}")

    except Exception as e:
        print(f"An error occurred during execution: {e}")
    finally:
        ltm.disconnect()