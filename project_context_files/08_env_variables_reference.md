# Environment Variables Quick Reference

## Field Mapping Variables
| Variable | Value | Purpose |
|----------|-------|---------|
| REQ_ID_COLUMN_CURRENT | requirement_id | Current ID column in UI |
| REQ_COLUMN_CURRENT | Object_Text | Current description column in UI |
| REQ_MODULE | module_name | Module column in UI |
| RSA_REQ_ID | req_id | RSA backend ID field |
| RSA_MODULE | req_module | RSA backend module field |
| RSA_TEXT | req_text | RSA backend text field |

## Database Configuration
| Variable | Value | Purpose |
|----------|-------|---------|
| UC_CONFIG_TABLE_NAME | use_case_config | Use case configuration table |
| SPACE_METADATA_TABLE_NAME | space_metadata | Space metadata table |
| ID | id | ID column name |
| CONSTANTS | constants | Constants column name |
| SPACE_ID | space_id | Space ID column |

## API Configuration
| Variable | Value | Purpose |
|----------|-------|---------|
| SERVICES_API | https://midas-d.ai.bosch.com/services/api/v1 | Base API URL |
| ORCHESTRATOR_LOOKUP_API | ${SERVICES_API}/metadata/lookup | Metadata lookup endpoint |
| ORCHESTRATOR_TABLE_QUERY_API | ${SERVICES_API}/table/query | Table query endpoint |
| ORCHESTRATOR_COLUMNS_API | ${SERVICES_API}/columns | Columns endpoint |
| VS_QUERY_API | ${SERVICES_API}/vector-store/query | Vector store query endpoint |
| SPACES_API | ${SERVICES_API}/spaces | Spaces endpoint |

## Authentication Roles
| Variable | Value | Purpose |
|----------|-------|---------|
| PLATFORM_ADMIN_role | IdM2BCD_ADM | Platform admin role |
| GB_ADMIN_role | IdM2BCD_GB_ADM | GB admin role |
| USER_role | IdM2BCD_USR | Standard user role |

## Model Configuration
| Variable | Value | Purpose |
|----------|-------|---------|
| ALL_MINI_LM_V2 | all-MiniLM-L6-v2 | English embedding model |
| ROBERTA_MODEL | xlm-roberta-base | Multilingual embedding model |

## Query Parameters
| Variable | Value | Purpose |
|----------|-------|---------|
| TABLE_NAME | table_name | Table name parameter |
| TABLE_FILTER_CONDITIONS | filter_conditions | Filter conditions parameter |
| TABLE_RETURN_COLUMN | return_columns | Return columns parameter |

## Configuration Keys
| Variable | Value | Purpose |
|----------|-------|---------|
| REQ_SPACES | req_spaces | Requirement spaces key |
| BASE_PROJECT | base_projects | Base projects key |
| MODULE_COLUMN | module_column | Module column key |
| EXCLUDED_COLUMNS | excluded_columns | Excluded columns key |
| UC_ID | uc_id | Use case ID key |
| PROJECT_NAME | project_name | Project name key |

## Column Configuration
| Variable | Value | Purpose |
|----------|-------|---------|
| REQ_ID_COLUMN | requirement_id | Requirement ID column |
| REQ_TEXT_COLUMN | requirement_text | Requirement text column |
| REQ_ID | requirement_id | Requirement ID field |
| REQ_TEXT | requirement_text | Requirement text field |

## Additional Parameters
| Variable | Value | Purpose |
|----------|-------|---------|
| NAME | name | Name field |
| SELECTED | selected | Selected field |
| FIELDS | fields | Fields key |
| SYS2_REQ_PHASE | sys2_req_phase | System 2 requirement phase |