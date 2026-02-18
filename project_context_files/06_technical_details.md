# RSA Technical Details

## System Architecture

### Platform Details
- **Base URL**: https://midas-d.ai.bosch.com
- **Admin Portal**: https://midas-q.ai.bosch.com/gb-admin/context-catalog
- **API Version**: v1
- **Service**: ss6-serviceapi-platform

## Database Configuration

### Primary Tables

#### use_case_config
- **Purpose**: Stores use case configurations
- **Key Columns**:
  - `id`: Use case identifier
  - `constants`: JSON configuration data
  - `base_projects`: List of associated projects
  - `req_spaces`: Space mappings

#### space_metadata
- **Purpose**: Stores space-specific metadata
- **Key Columns**:
  - `space_id`: Unique space identifier
  - `constants`: JSON metadata
  - `module_column`: Module field name
  - `excluded_columns`: Columns to exclude

## Environment Variables

### API Endpoints
```
SERVICES_API=https://midas-d.ai.bosch.com/services/api/v1
ORCHESTRATOR_LOOKUP_API=${SERVICES_API}/metadata/lookup
ORCHESTRATOR_TABLE_QUERY_API=${SERVICES_API}/table/query
ORCHESTRATOR_COLUMNS_API=${SERVICES_API}/columns
VS_QUERY_API=${SERVICES_API}/vector-store/query
SPACES_API=${SERVICES_API}/spaces
```

### Table Names
```
UC_CONFIG_TABLE_NAME=use_case_config
SPACE_METADATA_TABLE_NAME=space_metadata
```

### Column Names
```
ID=id
CONSTANTS=constants
SPACE_ID=space_id
REQ_ID_COLUMN=requirement_id
REQ_TEXT_COLUMN=requirement_text
MODULE_COLUMN=module_column
EXCLUDED_COLUMNS=excluded_columns
```

### Field Mappings
```
REQ_SPACES=req_spaces
BASE_PROJECT=base_projects
RSA_REQ_ID=req_id
RSA_MODULE=req_module
RSA_TEXT=req_text
```

### API Parameters
```
TABLE_NAME=table_name
TABLE_FILTER_CONDITIONS=filter_conditions
TABLE_RETURN_COLUMN=return_columns
```

### Authentication Roles
```
PLATFORM_ADMIN_role=IdM2BCD_ADM
GB_ADMIN_role=IdM2BCD_GB_ADM
USER_role=IdM2BCD_USR
```

### Embedding Models
```
ALL_MINI_LM_V2=all-MiniLM-L6-v2
ROBERTA_MODEL=xlm-roberta-base
```

## API Response Format

### Standard Response Structure
```json
{
  "status": {
    "code": 200,
    "success": true,
    "message": "Request successful"
  },
  "data": {
    // Response data
  },
  "metadata": {
    "timestamp": "2025-07-20T05:15:48.456259+00:00",
    "duration": "0.666s",
    "service": "ss6-serviceapi-platform",
    "locale": "en-US"
  }
}
```

## Vector Store Configuration

### Query Parameters
- `uc_id`: Use case identifier
- `question`: Query text
- `top_k`: Number of results
- `space_ids`: List of spaces to search
- `bm25_flag`: Boolean for BM25 algorithm
- `fetch_k`: Initial fetch count
- `metadata_filter`: Filter expression
- `model_name`: Embedding model selection

### Similarity Scoring
- Uses cosine similarity for vector comparison
- Threshold-based filtering (default: 0.93)
- Categories:
  - Exact Match (1.0)
  - Mostly/Partially Same (>= threshold)
  - Review Needed (< threshold)

## Authentication Flow

### Token-Based Authentication
1. User authenticates with Microsoft Azure AD
2. JWT token issued with role claims
3. Token validated on each API request
4. Roles checked against endpoint requirements

### Role Permissions
- **IdM2BCD_ADM**: Full platform access
- **IdM2BCD_GB_ADM**: Global business administration
- **IdM2BCD_USR**: Standard user access

## Data Processing Pipeline

### Requirement Upload
1. File uploaded to space
2. Data parsed and indexed
3. Text embeddings generated
4. Metadata extracted
5. Vector store updated

### Similarity Search
1. Query text embedded
2. Vector similarity calculated
3. Metadata filters applied
4. Results ranked by score
5. Differences highlighted

## Performance Considerations

### Caching
- 15-minute cache for web fetch operations
- Metadata lookup results cached
- Column information cached per session

### Optimization
- Batch processing for multiple queries
- Parallel API calls where possible
- Efficient vector indexing
- Query result pagination

## Error Handling

### HTTP Status Codes
- 200: Success
- 404: Resource not found
- 400: Bad request
- 401: Unauthorized
- 500: Internal server error

### Error Response Format
```json
{
  "message": "Error description",
  "error_code": 404,
  "severity": "warning",
  "details": "Additional information"
}
```

## Deployment Modes
- **local**: Development environment
- **cloud**: Production deployment
- Configuration loaded based on `deploymentMode` environment variable