# ADR-003: Communication Protocol Selection

## 1. Context & Problem Statement

Effective and efficient communication between the various agents and services is paramount for the multi-agent marketing system. Given the distributed nature of the architecture (as decided in ADR-001) and the need for real-time interactions, selecting the appropriate communication protocols and patterns is critical. This ADR addresses the challenge of establishing reliable, scalable, and performant communication channels within the system, including inter-agent messaging, external API interactions, and data exchange.

## 2. Decision Drivers

The selection of communication protocols is driven by the following key requirements and observations:

*   **Low Latency**: The system requires real-time communication, especially for agent handoffs and critical operations, necessitating protocols that minimize latency (e.g., 757ms average latency from 12,000 RPC calls analysis).
*   **Structured Communication**: The need for defined methods (e.g., `recommendAction`, `storeMemory`, `searchGraph` - 9 total methods) suggests a protocol that supports remote procedure calls (RPC).
*   **Multi-Agent Interaction**: Agents need to exchange complex JSON context, requiring a protocol that can efficiently serialize and deserialize structured data.
*   **Reliability**: Communication must be reliable, with mechanisms for error handling and retries, especially for critical operations.
*   **Scalability**: The protocol must support a high volume of concurrent connections and messages (e.g., 6,035 WebSocket sessions with 3.5 average messages), allowing for horizontal scaling of communication infrastructure.
*   **Flexibility**: The system should be adaptable to different transport layers (e.g., WebSocket primary, HTTP fallback) to ensure robustness and broad compatibility.
*   **Security**: The ability to implement scope-based access control (read/write/search/consolidate operations) and actor authentication (MCP-Server, Agent-Client, Optimizer-Worker) is crucial for securing communication.
*   **Resource Management**: Efficient resource URI routing (e.g., `db://leads`, `kg://graph`, `analytics://events`) is needed for managing access to various data sources and services.

## 3. Considered Options

### 3.1. Inter-Agent Communication Protocol

*   **Option A: RESTful HTTP/HTTPS**: A widely adopted, stateless protocol. Simple to implement and debug, but can be chatty for real-time interactions and might introduce higher latency due to request-response overhead.
    *   **Pros**: Ubiquitous, well-understood, good for request-response patterns, easy to scale horizontally.
    *   **Cons**: Less efficient for real-time, persistent connections; higher overhead per message; not ideal for push notifications.

*   **Option B: gRPC (HTTP/2 + Protocol Buffers)**: A high-performance, open-source RPC framework. Uses HTTP/2 for transport and Protocol Buffers for efficient serialization, supporting various communication patterns (unary, server streaming, client streaming, bidirectional streaming).
    *   **Pros**: High performance, low latency, efficient serialization, strong type checking, supports streaming, language-agnostic.
    *   **Cons**: Steeper learning curve, requires code generation, less human-readable payloads, firewall issues with HTTP/2.

*   **Option C: WebSockets**: Provides full-duplex communication channels over a single TCP connection. Ideal for real-time, bidirectional communication.
    *   **Pros**: Low latency, persistent connection, efficient for real-time updates, reduced overhead after handshake.
    *   **Cons**: More complex to manage state, not inherently designed for RPC, requires careful handling of disconnections and reconnections.

### 3.2. Message Broker for Asynchronous Communication

*   **Option A: Apache Kafka**: A distributed streaming platform designed for high-throughput, fault-tolerant data feeds. Excellent for event sourcing and large-scale data pipelines.
    *   **Pros**: High throughput, fault-tolerant, scalable, durable message storage, good for stream processing.
    *   **Cons**: Operational complexity, higher resource consumption, not ideal for traditional message queuing patterns (e.g., point-to-point).

*   **Option B: RabbitMQ**: A widely used open-source message broker that implements the Advanced Message Queuing Protocol (AMQP). Supports various messaging patterns (queues, topics, fanout).
    *   **Pros**: Mature, flexible routing, good for traditional message queuing, supports various protocols, good community support.
    *   **Cons**: Can be less performant than Kafka for very high throughput streaming, less emphasis on durable message storage by default.

*   **Option C: Redis Pub/Sub**: A simple publish/subscribe mechanism built into Redis. Lightweight and fast for real-time messaging, but messages are not persisted.
    *   **Pros**: Extremely fast, simple to use, low overhead.
    *   **Cons**: No message persistence, no delivery guarantees, not suitable for critical messages that must be processed.

### 3.3. Data Serialization Format

*   **Option A: JSON**: Human-readable, widely supported, and flexible. Good for general-purpose data exchange.
    *   **Pros**: Human-readable, easy to parse, language-agnostic, widely adopted.
    *   **Cons**: Verbose, higher payload size compared to binary formats, less efficient for very large datasets.

*   **Option B: Protocol Buffers (Protobuf)**: A language-neutral, platform-neutral, extensible mechanism for serializing structured data. Used with gRPC.
    *   **Pros**: Compact binary format, fast serialization/deserialization, strong schema enforcement, backward/forward compatibility.
    *   **Cons**: Not human-readable, requires schema definition and code generation, less flexible for ad-hoc data.

*   **Option C: Apache Avro**: A data serialization system that provides rich data structures and a compact, fast binary data format. Includes a schema definition language.
    *   **Pros**: Compact binary format, schema evolution, good for data warehousing and big data processing.
    *   **Cons**: Requires schema definition, less common for real-time inter-service communication compared to Protobuf.

## 4. Decision Outcome

Based on the decision drivers and considered options, the following communication protocols and patterns are selected:

### 4.1. Inter-Agent Communication Protocol: gRPC

**Decision**: gRPC is chosen as the primary inter-agent communication protocol.

**Rationale**:

*   **Performance and Latency**: gRPC's use of HTTP/2 and Protocol Buffers provides superior performance and lower latency compared to REST, which is crucial for real-time agent interactions and meeting the 757ms average latency requirement.
*   **Structured Communication**: The strong typing and schema enforcement of Protocol Buffers align perfectly with the need for defined methods (e.g., `recommendAction`, `storeMemory`) and structured data exchange between agents.
*   **Streaming Capabilities**: gRPC's support for various streaming patterns (server, client, bidirectional) will be valuable for scenarios requiring continuous data flow or long-lived connections, such as agent handoffs or real-time updates.
*   **Efficiency**: Protocol Buffers offer efficient serialization and deserialization, reducing payload size and processing overhead.
*   **Scalability**: gRPC is designed for high-performance microservices communication, supporting the system's scalability requirements.

### 4.2. Message Broker for Asynchronous Communication: RabbitMQ

**Decision**: RabbitMQ is chosen as the message broker for asynchronous communication.

**Rationale**:

*   **Flexible Routing**: RabbitMQ's robust routing capabilities (exchanges, queues, bindings) allow for complex messaging patterns, which are essential for the decentralized orchestration and event-driven microservices architecture (as decided in ADR-001 and ADR-002).
*   **Reliability and Durability**: RabbitMQ provides mechanisms for message persistence, acknowledgments, and consumer acknowledgments, ensuring reliable delivery of critical messages.
*   **Mature and Well-Supported**: As a widely adopted and mature message broker, RabbitMQ offers extensive documentation, community support, and a rich ecosystem of client libraries.
*   **Suitability for Queuing Patterns**: While Kafka excels at streaming, RabbitMQ is better suited for traditional message queuing patterns, such as task queues, work distribution, and point-to-point communication, which are prevalent in the multi-agent system.

### 4.3. Data Serialization Format: Protocol Buffers (for gRPC) and JSON (for other contexts)

**Decision**: Protocol Buffers will be used for data serialization within gRPC communications, and JSON will be used for other general-purpose data exchange (e.g., external APIs, configuration).

**Rationale**:

*   **Protocol Buffers for gRPC**: This is a natural choice as Protocol Buffers are integral to gRPC, providing efficient, strongly typed, and schema-enforced data serialization for inter-agent communication.
*   **JSON for Flexibility**: JSON's human-readability and widespread adoption make it suitable for external API interactions, logging, and configuration files where flexibility and ease of debugging are prioritized over maximum performance.

## 5. Consequences

### 5.1. Positive Consequences

*   **High Performance and Low Latency**: The combination of gRPC and Protocol Buffers will ensure efficient, high-speed communication between agents, crucial for real-time decision-making and agent handoffs.
*   **Robust Asynchronous Communication**: RabbitMQ provides a reliable and flexible messaging backbone for asynchronous tasks, event processing, and decoupling services, enhancing system resilience.
*   **Strong Type Safety**: Protocol Buffers enforce schema adherence, reducing runtime errors and improving data consistency across services.
*   **Scalability**: Both gRPC and RabbitMQ are designed for scalability, allowing the communication infrastructure to grow with the system's demands.
*   **Clear API Definitions**: gRPC's service definition (using `.proto` files) provides clear and unambiguous API contracts, simplifying inter-service integration.

### 5.2. Negative Consequences / Risks

*   **Increased Complexity**: Introducing gRPC and RabbitMQ adds new technologies to the stack, requiring developers to learn new concepts and tools, potentially increasing initial development overhead and operational complexity.
*   **Debugging Challenges**: Debugging gRPC communication can be more challenging than traditional HTTP/JSON due to its binary nature and HTTP/2 multiplexing. Similarly, debugging asynchronous message flows in RabbitMQ requires specialized tools and practices.
*   **Schema Management**: Managing Protocol Buffer schemas and ensuring backward/forward compatibility across different service versions can become complex as the system evolves.
*   **Resource Consumption**: Running and maintaining RabbitMQ instances requires dedicated resources and operational expertise.
*   **Firewall Considerations**: HTTP/2, used by gRPC, might require specific firewall configurations that are not always straightforward in all environments.