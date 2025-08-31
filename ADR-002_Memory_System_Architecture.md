# ADR-002: Memory System Architecture

## 1. Context & Problem Statement

To enable adaptive learning and intelligent decision-making within the multi-agent marketing system, a robust and efficient memory system is essential. The problem involves designing a multi-tiered memory architecture that can store, retrieve, and consolidate various types of information, from short-term conversational context to long-term knowledge graphs. This ADR focuses on defining the structure and mechanisms for the memory system to support the agents' learning and operational needs.

## 2. Decision Drivers

The design of the memory system is driven by the following requirements and observations:

*   **Adaptive Learning**: The system needs to learn and adapt over time, requiring different types of memory to capture short-term interactions, long-term preferences, episodic experiences, and semantic knowledge.
*   **Real-time Context**: Short-term memory is crucial for maintaining conversational context across 2,500 active conversations, necessitating efficient storage and retrieval with TTL mechanisms.
*   **Personalization**: Long-term memory, including RFM scoring (0.50 average score across 3,020 leads), is vital for personalizing interactions and campaigns based on historical lead behavior.
*   **Pattern Recognition**: Episodic memory, derived from 250 episodes with outcome scoring, is needed to identify and leverage successful strategies and playbooks.
*   **Knowledge Representation**: Semantic memory, represented as a knowledge graph with 500 weighted triples, is essential for deep reasoning and understanding of domain knowledge.
*   **Memory Consolidation**: The ability to transfer relevant information from short-term to long-term memory is critical for continuous learning and avoiding information loss.
*   **Performance**: Memory optimization features like LRU eviction, compression, and distributed caching are necessary to ensure sub-100ms retrieval times, especially for high-volume interaction metadata.

## 3. Considered Options

### 3.1 4-Tier Memory System

*   **Option A: Single, Unified Database**: Store all memory types (short-term, long-term, episodic, semantic) in a single database (e.g., PostgreSQL).
    *   **Pros**: Simplicity of management, ACID compliance.
    *   **Cons**: Performance bottlenecks for diverse access patterns, difficulty in optimizing for different data lifecycles (TTL vs. persistent), complex indexing for semantic graphs.
*   **Option B: Specialized Databases per Tier**: Use different database technologies optimized for each memory tier (e.g., Redis for short-term, PostgreSQL for long-term, Graph DB for semantic).
    *   **Pros**: Optimal performance for each memory type, leverages specialized features of each database.
    *   **Cons**: Increased operational complexity, data synchronization challenges, higher infrastructure cost.
*   **Option C: Hybrid Approach**: Combine a general-purpose database for structured data with specialized solutions for specific needs (e.g., PostgreSQL for long-term/episodic, Redis for short-term, dedicated graph database for semantic).
    *   **Pros**: Balances performance and manageability, allows for targeted optimization.
    *   **Cons**: Still introduces some operational complexity, requires careful integration.

### 3.2 Memory Consolidation Engine

*   **Option A: Batch Processing**: Consolidate memories periodically using batch jobs (e.g., daily ETL).
    *   **Pros**: Simpler to implement, less resource-intensive during peak operational hours.
    *   **Cons**: Latency in memory updates, potential for stale information, not suitable for real-time adaptation.
*   **Option B: Event-Driven Microservices**: Use dedicated microservices triggered by events to perform real-time memory consolidation.
    *   **Pros**: Real-time updates, highly responsive, supports continuous learning.
    *   **Cons**: Increased complexity in event handling and distributed transactions, requires robust error handling.
*   **Option C: Agent-Driven Consolidation**: Each agent is responsible for consolidating its own relevant memories.
    *   **Pros**: Decentralized, reduces central orchestration.
    *   **Cons**: Inconsistent consolidation logic across agents, potential for data duplication or conflicts.

### 3.3 Memory Optimization Features

*   **Option A: Manual Optimization**: Rely on manual tuning of database queries, indexing, and application-level caching.
    *   **Pros**: Direct control.
    *   **Cons**: Time-consuming, error-prone, difficult to scale.
*   **Option B: Automated Caching and Eviction Policies**: Implement automated caching mechanisms (e.g., Redis, Memcached) with LRU or other eviction policies.
    *   **Pros**: Improves retrieval speed significantly, reduces database load, automated management.
    *   **Cons**: Cache invalidation challenges, potential for data staleness if not managed carefully.
*   **Option C: Data Compression at Storage Layer**: Apply compression algorithms directly at the storage level.
    *   **Pros**: Reduces storage costs, potentially faster I/O.
    *   **Cons**: Increased CPU overhead for compression/decompression, might not be suitable for all data types.

## 4. Decision Outcome

Based on the decision drivers and considered options, the following architectural decisions are made:

### 4.1 4-Tier Memory System: Hybrid Approach with Specialized Databases

*   **Decision**: A hybrid approach has been adopted, utilizing specialized database technologies for each memory tier to leverage their strengths while maintaining a cohesive system.
    *   **Short-term Memory**: Redis is used for its in-memory, high-speed data storage capabilities, ideal for TTL-based conversation contexts (2,500 active contexts).
    *   **Long-term Memory**: PostgreSQL is used to store long-term lead preferences and RFM scores (3,020 leads), providing robust relational capabilities and data integrity, with connection pooling for efficient resource management.
    *   **Episodic Memory**: PostgreSQL is also used for episodic memory (250 episodes), storing structured data about past interactions and their outcomes.
    *   **Semantic Memory**: A dedicated graph database (e.g., Neo4j or Amazon Neptune) is employed for the knowledge graph (500 weighted triples), optimized for graph traversal and semantic reasoning.
*   **Rationale**: This approach balances performance and manageability. Redis provides the necessary speed for real-time short-term context, while PostgreSQL offers reliability for structured long-term and episodic data with optimized connection handling. A graph database is essential for efficient semantic reasoning, which is a core requirement for adaptive learning.

### 4.2 Memory Consolidation Engine: Event-Driven Microservices

*   **Decision**: Memory consolidation is handled by event-driven microservices. These services listen for specific events (e.g., conversation completion, lead status change, successful campaign outcome) and trigger the transfer and processing of data between memory tiers.
*   **Rationale**: This enables real-time memory updates and continuous learning, which is critical for adaptive learning. For example, successful patterns (outcome_score > 0.7) can be extracted and moved to episodic memory as soon as they are identified. Metrics collection is also integrated to monitor memory consolidation processes and performance. While more complex to implement initially, it provides the responsiveness required for dynamic marketing scenarios.

### 4.3 Memory Optimization Features: Automated Caching and Compression

*   **Decision**: Automated caching and data compression have been implemented to optimize memory performance.
    *   **Automated Caching**: Redis serves as a distributed cache for frequently accessed data from long-term and episodic memories, ensuring sub-100ms retrieval times. LRU eviction policies are configured.
    *   **Compression**: Compression algorithms are applied to high-volume interaction metadata before storage in long-term memory, reducing storage footprint and improving I/O efficiency.
*   **Rationale**: These features directly address the performance requirements, ensuring quick access to memory data and efficient storage utilization. Automated caching reduces the load on primary databases, while compression helps manage the volume of interaction data. Metrics collection is also integrated to monitor caching effectiveness and compression ratios.

## 5. Consequences

### 5.1 Positive Consequences

*   **Optimized Performance**: Utilizing specialized databases for each memory tier ensures optimal read/write performance and efficient data management tailored to specific access patterns.
*   **Adaptive Learning**: The event-driven consolidation engine facilitates real-time learning and adaptation by continuously updating and transferring knowledge between memory tiers.
*   **Scalability**: The distributed nature of Redis and graph databases, combined with PostgreSQL's scalability features, allows the memory system to handle increasing data volumes and query loads.
*   **Rich Knowledge Representation**: The dedicated graph database for semantic memory enables complex reasoning and a deeper understanding of domain knowledge, crucial for intelligent agent behavior.
*   **Efficient Resource Utilization**: Automated caching and compression reduce the load on primary databases and optimize storage costs.

### 5.2 Negative Consequences & Risks

*   **Increased Operational Complexity**: Managing multiple database technologies (Redis, PostgreSQL, Graph DB) introduces significant operational overhead in terms of deployment, monitoring, backup, and maintenance.
*   **Data Synchronization Challenges**: Ensuring data consistency and integrity across different database systems, especially during memory consolidation, requires careful design and robust error handling.
*   **Integration Complexity**: Integrating various database technologies and event-driven microservices can be complex, requiring well-defined APIs and communication protocols.
*   **Cost**: Utilizing multiple specialized database solutions might incur higher infrastructure and licensing costs compared to a single, unified database approach.
*   **Debugging**: Debugging issues that span across different memory tiers and consolidation processes can be challenging due to the distributed nature of the system.