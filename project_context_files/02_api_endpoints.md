# RSA API Endpoints Documentation

## Base Configuration
- **Base URL**: `https://midas-d.ai.bosch.com/services/api/v1`
- **Authentication**: Role-based (IdM2BCD_ADM, IdM2BCD_GB_ADM, IdM2BCD_USR)

![Services API Page](../context_files/services_api_page.png)

## API Endpoints

### 1. Get Base Projects
**Endpoint**: `GET /rsa/ss6/v1/base-projects/{ucId}`

**Purpose**: Retrieves base projects configured for a use case

**Parameters**:
- `ucId`: Use case ID (path parameter)

**Response Example**:
```json
{
  "base_projects": ["RSA_Test_1", "RSA_Test_2", "RSA_Test_3"]
}
```

### 2. Create DOORS Requirements Space
**Endpoint**: `POST /rsa/ss6/v1/doors-requirements`

**Purpose**: Creates a space for uploading DOORS requirements

**Request Body**:
```json
{
  "ucId": "b42f2fe0-0213-45ca-a195-e9e85e0a25b6",
  "projectName": "MyProject"
}
```

**Authentication Required**: Yes

### 3. Get DOORS Requirements File
**Endpoint**: `GET /rsa/ss6/v1/doors-requirements/{ucid}/{project_name}`

**Purpose**: Retrieves previously uploaded DOORS requirements file

**Parameters**:
- `ucid`: Use case ID
- `project_name`: Project name

**Response**: File download (JSON format)

### 4. Get Modules
**Endpoint**: `GET /rsa/ss6/v1/modules/{ucId}`

**Purpose**: Retrieves available modules for a use case and base project

**Parameters**:
- `ucId`: Use case ID
- `baseProject`: Base project name (query parameter)

**Response Example**:
```json
{
  "modules": [
    "Service 11 Diagnostic Reset Preconditions",
    "Diag Session Change Request"
  ]
}
```

### 5. Get Attributes
**Endpoint**: `GET /rsa/ss6/v1/attributes/{ucId}`

**Purpose**: Retrieves available attributes for filtering

**Parameters**:
- `ucId`: Use case ID
- `baseProject`: Base project name (query parameter)

**Response Example**:
```json
{
  "attributes": [
    {"typ": "typ"},
    {"priority": "priority"},
    {"status": "status"}
  ]
}
```

### 6. Get Attribute Values
**Endpoint**: `GET /rsa/ss6/v1/attribute/{ucId}/values`

**Purpose**: Retrieves unique values for a specific attribute

**Parameters**:
- `ucId`: Use case ID
- `baseProject`: Base project name (query parameter)
- `attribute`: Attribute name (query parameter)

**Response Example**:
```json
{
  "values": ["Requirement", "Heading", "Information"]
}
```

### 7. Find Similar Requirements
**Endpoint**: `POST /rsa/ss6/v1/similar-requirements`

**Purpose**: Core RSA functionality - finds similar requirements

**Request Body**:
```json
{
  "requirementGroup": {
    "requirementId": "Req-123",
    "requirement": "The system shall authenticate users",
    "ucId": "b42f2fe0-0213-45ca-a195-e9e85e0a25b6",
    "modules": ["Authentication"],
    "baseProjects": ["RSA_Test_3"],
    "threshold": 0.93,
    "topK": 5,
    "attributes": [{"typ": "typ"}],
    "attributeValues": [{
      "attribute": "typ",
      "values": [{"originalValue": "Requirement", "newValue": "requirement"}]
    }]
  }
}
```

**Response Example**:
```json
{
  "similar-requirement": [{
    "requirement_id_new": "Req-123",
    "requirement_new": "The system shall authenticate users",
    "requirement_new_tags": "<div>The system shall authenticate users</div>",
    "requirement_id_old": "Old-123",
    "requirement_base": "The system must authenticate users",
    "requirement_base_tags": "<div>The system <span style=\"color: blue;\">must</span> authenticate users</div>",
    "in_context_similarity_score": 0.92,
    "category": "Mostly/Partially Same"
  }]
}
```

## Authentication Roles
- `IdM2BCD_ADM`: Platform administrator
- `IdM2BCD_GB_ADM`: Global business administrator
- `IdM2BCD_USR`: Standard user

## Embedding Models
- **English**: `all-MiniLM-L6-v2`
- **Multilingual**: `xlm-roberta-base`