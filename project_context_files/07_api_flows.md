# RSA API Flow Examples

## 1. Similar Requirements Search Flow

### Trigger: POST /rsa/ss6/v1/similar-requirements

**Flow Sequence**:
1. User submits requirement for similarity check
2. System fetches use case configuration
3. Retrieves space IDs for selected base projects
4. Gets module column from space metadata
5. Queries vector store with filters
6. Highlights differences in results
7. Categorizes similarity scores
8. Returns ranked results

**Key Functions Called**:
- `handle_get_final_similarity()`
- `fetch_rsa_space_info()`
- `get_metadata_lookup()`
- `get_fewshots()`
- `get_vs_query()`
- `highlight_string_differences()`
- `categorize_similarity()`

## 2. Module Retrieval Flow

### Trigger: GET /rsa/ss6/v1/modules/{ucId}

**Flow Sequence**:
1. User requests modules for use case and base project
2. System fetches space information
3. Gets space ID for the base project
4. Retrieves module column name from metadata
5. Queries for distinct module values
6. Returns sorted module list

**Key Functions Called**:
- `handle_get_modules()`
- `fetch_rsa_space_info()`
- `get_metadata_lookup()`
- `get_table_query()`

## 3. Attribute Discovery Flow

### Trigger: GET /rsa/ss6/v1/attributes/{ucId}

**Flow Sequence**:
1. User requests available attributes
2. System fetches space information
3. Gets all columns from space
4. Filters out excluded and standard columns
5. Returns available attributes

**Key Functions Called**:
- `handle_get_attributes()`
- `fetch_rsa_space_info()`
- `get_metadata_lookup()`
- `fetch_columns()`

## 4. DOORS Requirements Retrieval Flow

### Trigger: GET /rsa/ss6/v1/doors-requirements/{ucid}/{project_name}

**Flow Sequence**:
1. User requests previously uploaded file
2. System searches for space by metadata
3. Retrieves file list from space
4. Downloads file content
5. Returns file as streaming response

**Key Functions Called**:
- `handle_get_requirements_file()`
- `get_space_file()`
- `find_space_by_metadata()`

## Common Patterns

### Authentication Check
- All endpoints validate user token
- Roles checked against required permissions
- Token passed through API calls

### Error Handling
- HTTP exceptions re-raised
- Generic exceptions wrapped with 500 status
- Detailed error messages logged

### Configuration Access
- Environment variables loaded via `environment.py`
- Config values accessed throughout flow
- Database queries use configured table/column names