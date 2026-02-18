## 6. Runtime View
The Runtime View describes the dynamic behavior and interactions of the RSA system's building blocks through various scenarios. It provides insight into how components collaborate to perform key functions, handle requests, and manage operational tasks.

### 6.1 Purpose and Scope
- **Objective:** To detail the interactions between building blocks during runtime, ensuring that dynamic behaviors align with architectural expectations.
- **Scope:** Includes scenarios such as API interactions, system requests, metadata retrieval, and configuration management.

> **Tip 6-1:** Always map existing building blocks to the activities within runtime scenarios to maintain consistency between static and dynamic views.

### 6.2 Objective
- **Objective:** To provide detailed scenarios that illustrate the runtime interactions and behaviors of the RSA system's components.
  [Link to Runtime view.](https://github.boschdevcloud.com/MiDAS/RSA_SS6_Backend/blob/main/ss6-rsa/docs/architecture/diagrams/ADMIN-FLOW-RSA.vsdx)

### 6.2.1 Key Scenarios - Admin Flow

#### Overview
This document summarizes the admin flow for the RSA product, detailing key scenarios for managing project configurations and metadata.

#### Prerequisites
- Requirements at sys2 space

#### Scenarios

1. **Fetching Project Information**
   - **Endpoint:** `/rsa/ss6/v1/gb-admin/org-units/{orgUnitId}/info`
   - **Arguments:**
     - `orgUnitId`
     - `systemType`
   - **Description:** Retrieves project information associated with a given organization unit ID.

2. **Fetching Metadata**
   - **Endpoint:** `/orchestration/api/v1/metadata/lookup`
   - **Arguments:**
     - `table_name`
     - `filter_conditions`
     - `return_columns`
   - **Description:** Looks up metadata in the orchestration system based on specified filters. Returns relevant project metadata.

3. **Fetching Space Data**
   - **Endpoint:** `/orchestration/api/v1/spaces/{space_id}`
   - **Arguments:**
     - `space_id`
     - `filter_conditions`
     - `return_columns`
     - `is_summary`
   - **Description:** Retrieves information about uploaded tables and space details.

4. **Configuring Project Data**
   - **Endpoint:** `/rsa/ss6/v1/gb-admin/config/`
   - **Arguments:**
     - `projectId`
     - `reqFields`
     - `baseProjects`
     - `systemType`
   - **Description:** Saves configuration details for the project, ensuring that required fields are properly set up.

5. **Saving Configuration**
   - **Action:** Save the configuration and return a confirmation response.
   - **Description:** The system processes and stores the provided configuration details.

### Summary
The RSA admin flow outlines the necessary steps for retrieving project information, fetching metadata, and configuring project settings, ensuring the system is properly set up for operational use.

