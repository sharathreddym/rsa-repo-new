# RSA Configuration Flow

## Overview
The RSA system configuration follows a specific workflow to set up projects for requirement similarity analysis.

![Use Case Configuration Page](../context_files/uc_config_page.png)

## Configuration Steps

### Step 1: Project Creation
**Location**: GB Admin > Project Administration

![Project Administration - User Addition](../context_files/project_Administration_page_user_addition.png)

1. Create new project in the system
2. Define project hierarchy (GB, BU, PDCL)
3. Assign project permissions
4. Set project metadata

### Step 2: Artifact Upload
**Location**: Context Catalog > Projects tab

![Context Catalogue Artifacts](../context_files/context_catalogue_artifacts.png)

1. Select the created project
2. Navigate to appropriate space (e.g., SYS.2 Requirements Analysis)
3. Upload requirement files:
   - Excel format (.xlsx)
   - JSON format (.json)
4. Monitor upload progress
5. Verify artifact status

### Step 3: Use Case Configuration
**Location**: Use Case Configuration

![Use Case Configuration Page 2](../context_files/uc_config_page2.png)

1. Create or select use case
2. Link project to use case
3. Configure field mappings:
   - Map ID field to appropriate column
   - Map Module Name field
   - Map Description field
4. Save configuration

![Save Configuration - Additional Text Description Column](../context_files/uc_save_config_additoinal_text_desc_column.png)

### Step 4: Field Mapping Configuration
**Process**:

1. System fetches available columns from uploaded data
2. User selects mapping for each RSA field:
   ```
   RSA Field → Data Column
   req_id → requirement_id
   req_module → module_name
   req_text → Object_Text
   ```
3. Configuration saved to `use_case_config` table

## Configuration Data Flow

```mermaid
graph TD
    A[Project Creation] --> B[Space Assignment]
    B --> C[Artifact Upload]
    C --> D[Column Discovery]
    D --> E[Field Mapping]
    E --> F[Configuration Storage]
    F --> G[RSA Ready]
```

## Key Configuration Tables

### use_case_config
Stores:
- Use case ID
- Base projects list
- Field mappings
- Space assignments

### space_metadata
Stores:
- Space configuration
- Module column name
- Excluded columns
- Custom metadata

## Configuration Validation

### Checks Performed:
1. **Project Existence**: Verify project exists in hierarchy
2. **Space Availability**: Ensure space is created and accessible
3. **Data Upload**: Confirm artifacts uploaded successfully
4. **Column Mapping**: Validate all required fields mapped
5. **Permission Check**: User has access to configured resources

## Common Configuration Patterns

### Standard Configuration
```json
{
  "use_case_id": "b42f2fe0-0213-45ca-a195-e9e85e0a25b6",
  "base_projects": ["RSA_Test_1", "RSA_Test_2"],
  "req_spaces": {
    "RSA_Test_1": "space-id-1",
    "RSA_Test_2": "space-id-2"
  },
  "field_mappings": {
    "req_id": "requirement_id",
    "req_module": "module_name",
    "req_text": "Object_Text"
  }
}
```

### Multi-Project Configuration
- Multiple base projects can share same field mappings
- Each project maintains separate space
- Unified search across all configured projects

## Configuration Best Practices

1. **Consistent Naming**: Use standard column names across projects
2. **Data Validation**: Verify data format before upload
3. **Field Selection**: Choose most descriptive columns for mapping
4. **Module Organization**: Maintain clear module hierarchy
5. **Regular Updates**: Keep configurations synchronized with data changes

## Troubleshooting Configuration

### Common Issues:
1. **Missing Columns**: Uploaded data doesn't contain expected columns
2. **Space Not Found**: Project space not properly created
3. **Permission Denied**: User lacks access to project/space
4. **Invalid Mapping**: Selected column doesn't exist in data

### Resolution Steps:
1. Verify data format matches expected structure
2. Check space creation in Context Catalog
3. Confirm user roles and permissions
4. Re-upload data with correct columns