# RSA Field Mappings Configuration

## Overview
The RSA system allows configurable mapping of three core searchable fields (ID, Module Name, Description) to any column in the uploaded data through the UI.

## Core Field Mappings

| UI Field | RSA Field | Environment Variable | Default Column |
|----------|-----------|---------------------|----------------|
| **ID** | `req_id` | `RSA_REQ_ID` | `requirement_id` |
| **Module Name** | `req_module` | `RSA_MODULE` | `module_name` |
| **Description** | `req_text` | `RSA_TEXT` | `Object_Text` |

## Environment Variables

### Current Column Mappings (UI Side)
```
REQ_ID_COLUMN_CURRENT = "requirement_id"      # ID field column in UI
REQ_COLUMN_CURRENT = "Object_Text"            # Description field column in UI  
REQ_MODULE = "module_name"                    # Module Name field column in UI
```

### RSA Field Names (Backend)
```
RSA_REQ_ID = "req_id"                         # RSA ID field
RSA_MODULE = "req_module"                     # RSA Module field  
RSA_TEXT = "req_text"                         # RSA Description/Text field
```

## Field Mapping Logic

### Key Mapping Dictionary
```python
rsa_keys_mapping = {
    env.RSA_REQ_ID: env.REQ_ID,           # Maps req_id -> requirement_id
    env.RSA_MODULE: env.REQ_MODULE,       # Maps req_module -> module_name  
    env.RSA_TEXT: env.REQ_TEXT,           # Maps req_text -> Object_Text
    env.RSA_BASE_PROJECTS: env.BASE_PROJECT,
}
```

### Field Configuration Structure
```python
rsa_fields_map = {
    env.SYS2_REQ_PHASE: [env.RSA_REQ_ID, env.RSA_MODULE, env.RSA_TEXT],
}
```

## How Field Mapping Works

1. **Column Discovery**: The `fetch_rsa_columns()` method retrieves available columns from the space
2. **Field Configuration**: For each RSA field (ID, Module, Text), users can select which column to map
3. **Configuration Storage**: Mappings are saved in the `use_case_config` table
4. **Runtime Mapping**: When querying, the system uses the mapped columns to retrieve data

## Key Functions

- `fetch_rsa_columns()`: Retrieves available columns from a space
- `add_columns()`: Adds field mapping configuration
- `match_rsa_config()`: Matches saved configurations with available columns
- `process_fields()`: Processes field mappings during configuration matching

## Implementation Files
- `gb_admin_service.py`: Contains field mapping logic
- `config.env`: Stores environment variable values
- `environment.py`: Loads and provides access to environment variables