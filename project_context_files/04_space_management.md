# RSA Space Management

## Overview
Spaces are storage containers for requirement data in the RSA system. Each project can have multiple spaces associated with different phases of development.

## Space Types

### Common Space Names
- SYS.1 Requirements Elicitation
- SYS.2 Requirements Analysis
- SYS.3 Architectural Design
- SYS.4 Integration Test
- SYS.5 Qualification Test
- SWE.1 Requirement Analysis
- SWE.2 Architectural Design
- SWE.3 Detail Design
- SWE.4 Unit Verification
- SWE.5 Integration Test
- SWE.6 Qualification Test

## Space Identifiers

### Key IDs
- **space_id**: Unique identifier for each space (UUID format)
- **org_unit_id**: Organization unit the space belongs to
- **space_type_id**: Type classification for the space

### Example from Context
```
Project: test-july19-ref
org_unit_id: 89ad647c-ddc0-4088-8032-8c0718340c52
space_type_id: 2bb4f619-3c85-47f1-b058-0aa03ff58a76
space_id: e89b7831-6326-49f7-958c-5d500457ec21
Space Name: SYS.2 Requirements Analysis
```

## Space Operations

### 1. Space Creation
- Created through GB Admin > Context Catalog
- Associated with specific projects
- Metadata includes ucId and project_name

### 2. Data Upload
- Excel/JSON files uploaded to spaces
- Each space tracks number of artifacts
- Upload progress monitored

### 3. Space Querying
```
GET /services/api/v1/spaces/{space_id}
GET /services/api/v1/spaces/org-units/{org_unit_id}
GET /services/api/v1/spaces/{space_id}/artifacts
```

## Space Metadata

### Stored Information
- Module column mapping
- Excluded columns list
- Requirement ID column name
- Text column name
- Custom configurations

### Space Response Structure
```json
{
  "data": {
    "modulefullname": {
      "0": "/PP6_Nissan_J32V/10 - Stakeholder Specs/Archive/2020T3_SWEET400_to_BOSCH"
    },
    "modulename": {
      "0": "2020T3_SWEET400_to_BOSCH"
    },
    "requirement_id": {
      "0": "1-4147106800294823-O-1-0018d8c7"
    }
  }
}
```

## Space Configuration

### Environment Variables
```
SPACE_METADATA_TABLE_NAME=space_metadata
SPACE_ID=space_id
REQ_SPACES=req_spaces
```

### Database Tables
- `space_metadata`: Stores space configuration
- `use_case_config`: Links spaces to use cases

## Artifact Management

### Artifact Properties
- ID: Unique identifier
- Name: File name (e.g., "Historic_updated_id.json")
- Description: Purpose of the artifact
- Progress: Upload percentage
- Status: Current state (Completed, In Progress, etc.)

### Example Artifact
```json
{
  "id": "76de40bc-273a-4c70-b3f6-55450fd43c4c",
  "name": "Historic_updated_id.json",
  "description": "test data",
  "progress": "100.00%",
  "status": "Completed"
}
```

## Space Selection in RSA

1. Use case configuration determines available spaces
2. Base project selection maps to specific space IDs
3. Space metadata determines available columns and fields
4. Vector store queries use space IDs for data retrieval