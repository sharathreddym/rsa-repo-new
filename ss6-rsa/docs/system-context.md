| **External Entity**       | **Input to System**                | **Output from System**               | **Description**                                        |  
|---------------------------|------------------------------------|-------------------------------------|--------------------------------------------------------|  
| Engineers/Analysts        | Requirements for similarity analysis | Similarity scores, Categories | Users input requirements and receive similarity analysis outputs. |  
| Requirement Management System | Requirements                       | Similarity metadata, structured comparison data | Stores requirements and provides input for similarity evaluation. |  
| LLM                       | Input requirements                 | Similarity assessment, key differences | Processes data to compute contextual similarity between requirements. |  
| Vector Database (e.g., Qdrant) | Embedding vectors of requirements | Retrieved top-k similar requirements | Stores and retrieves similar requirements efficiently. |  

| **External Entity**       | **Communication Channel** | **Protocol** | **Data Format** | **Description**                                        |  
|---------------------------|---------------------------|--------------|-----------------|--------------------------------------------------------|  
| Requirement Management System | Database Connection        | SQL          | Structured Data  | Stores and retrieves requirements from the database. |  
| LLM API                   | API Calls                 | HTTP         | JSON            | Communicates with the LLM to generate similarity scores. |  
| Vector Database (e.g., Qdrant) | API Calls                 | HTTP         | JSON            | Stores and retrieves embedding vectors for efficient similarity search. |  

| **Interface Name**        | **Purpose**                    | **Data Exchanged**                       | **Protocols/Standards** | **Description**                                        |  
|---------------------------|--------------------------------|------------------------------------------|-------------------------|--------------------------------------------------------|  
| Requirement Management System API | To store and retrieve requirements | Requirements, metadata                  | SQL                     | Interface for interacting with the requirement management system. |  
| LLM API                   | To generate similarity assessments | Input requirements, similarity scores  | HTTP                    | Interface to communicate with the LLM for similarity evaluation. |  
| Vector Database API        | To retrieve similar requirements | Embedding vectors, retrieved results top-k  | HTTP                    | Interface to fetch and compare requirements from the vector store. |  


