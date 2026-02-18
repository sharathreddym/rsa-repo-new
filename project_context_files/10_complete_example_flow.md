# Complete RSA Configuration Example: test-july19-ref Project

## Overview
This document provides a complete walkthrough of RSA configuration using the "test-july19-ref" project as an example, showing how all the components work together.

## Key Identifiers in This Example

### Project Information
- **Project Name**: test-july19-ref
- **Context Catalogue ID**: `2bb4f619-3c85-47f1-b058-0aa03ff58a76` (represents "Projects" Tab)
- **Organization Unit ID**: `89ad647c-ddc0-4088-8032-8c0718340c52`
- **Space Type ID**: `2bb4f619-3c85-47f1-b058-0aa03ff58a76`
- **Space ID**: `e89b7831-6326-49f7-958c-5d500457ec21` (SYS.2 Requirements Analysis)

## Step-by-Step Configuration Flow

### 1. Project Setup in GB Admin

The project "test-july19-ref" is created with:
- Organization unit assigned: `89ad647c-ddc0-4088-8032-8c0718340c52`
- Project hierarchy defined (M → GB → BU → PDCL → Project)

### 2. Space Creation and Data Upload

#### Space Details
- **Space Name**: SYS.2 Requirements Analysis
- **Space ID**: `e89b7831-6326-49f7-958c-5d500457ec21`
- **Artifacts**: 1 file uploaded - "Historic_updated_id.json"

#### API Call to Get Space Information
```bash
GET https://midas-q.ai.bosch.com/services/api/v1/spaces/e89b7831-6326-49f7-958c-5d500457ec21?is_summary=false
```

#### Response Shows Data Structure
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

### 3. Available Spaces for the Organization Unit

#### API Call to List All Spaces
```bash
GET https://midas-q.ai.bosch.com/services/api/v1/spaces/org-units/89ad647c-ddc0-4088-8032-8c0718340c52?space_type_id=2bb4f619-3c85-47f1-b058-0aa03ff58a76
```

#### Response Shows Available Spaces
```json
{
  "data": [
    {
      "id": "e89b7831-6326-49f7-958c-5d500457ec21",
      "name": "SYS.2 Requirements Analysis",
      "description": "project_space",
      "number_of_artifacts": 1,
      "disabled": false
    },
    {
      "id": "638b4145-c3ad-4369-9f34-19154a8a356d",
      "name": "SWE.1 Requirement Analysis",
      "description": "project_space",
      "number_of_artifacts": 0,
      "disabled": false
    }
    // ... other spaces
  ]
}
```

### 4. Artifact Details in the Space

#### API Call to Get Artifacts
```bash
GET https://midas-q.ai.bosch.com/services/api/v1/spaces/e89b7831-6326-49f7-958c-5d500457ec21/artifacts
```

#### Response Shows Uploaded File
```json
{
  "data": [
    {
      "id": "76de40bc-273a-4c70-b3f6-55450fd43c4c",
      "name": "Historic_updated_id.json",
      "description": "test data",
      "progress": "100.00%",
      "status": "Completed"
    }
  ]
}
```

### 5. RSA Configuration

After the data is uploaded, the RSA configuration would:

1. **Map the space to a use case**:
   - Use Case ID: (e.g., `b42f2fe0-0213-45ca-a195-e9e85e0a25b6`)
   - Base Project: "test-july19-ref"
   - Space ID: `e89b7831-6326-49f7-958c-5d500457ec21`

2. **Configure field mappings** based on available columns:
   - `requirement_id` → RSA ID field (`req_id`)
   - `modulename` → RSA Module field (`req_module`)
   - `Object_Text` → RSA Description field (`req_text`)

3. **Store configuration** in `use_case_config` table:
   ```json
   {
     "req_spaces": {
       "test-july19-ref": "e89b7831-6326-49f7-958c-5d500457ec21"
     },
     "base_projects": ["test-july19-ref"],
     "field_mappings": {
       "req_id": "requirement_id",
       "req_module": "modulename",
       "req_text": "Object_Text"
     }
   }
   ```

### 6. Using RSA for Similarity Search

Once configured, users can:

1. **Search for similar requirements**:
   - Select base project: "test-july19-ref"
   - Choose module: "2020T3_SWEET400_to_BOSCH"
   - Enter requirement text
   - Set similarity threshold

2. **The system will**:
   - Query space `e89b7831-6326-49f7-958c-5d500457ec21`
   - Use configured field mappings
   - Return similar requirements with scores

## Data Flow Summary

```
1. Context Catalogue (space_type_id: 2bb4f619-3c85-47f1-b058-0aa03ff58a76)
   ↓
2. Organization Unit (org_unit_id: 89ad647c-ddc0-4088-8032-8c0718340c52)
   ↓
3. Space Creation (space_id: e89b7831-6326-49f7-958c-5d500457ec21)
   ↓
4. Data Upload (artifact_id: 76de40bc-273a-4c70-b3f6-55450fd43c4c)
   ↓
5. RSA Configuration (field mappings + use case assignment)
   ↓
6. Ready for Similarity Search
```

## Key Relationships

- **Context Catalogue Tab** (`2bb4f619-3c85-47f1-b058-0aa03ff58a76`) → Contains Projects
- **Organization Unit** (`89ad647c-ddc0-4088-8032-8c0718340c52`) → Owns Multiple Spaces
- **Space** (`e89b7831-6326-49f7-958c-5d500457ec21`) → Contains Requirement Data
- **Artifact** (`76de40bc-273a-4c70-b3f6-55450fd43c4c`) → Actual Data File

## Important Notes

1. The `space_type_id` and `context_catalogue_id` are the same (`2bb4f619-3c85-47f1-b058-0aa03ff58a76`), indicating this is a project-type space
2. Each space can have multiple artifacts, but in this example, only one file is uploaded
3. The space must be enabled (`"disabled": false`) to be used in RSA
4. The uploaded data structure determines available columns for field mapping