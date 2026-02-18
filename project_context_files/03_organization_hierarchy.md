# RSA Organization Hierarchy

## Overview
RSA Projects follow a strict hierarchical organization structure that determines access rights and data organization.

![Project Hierarchy](../context_files/project_hierarchy.png)

## Hierarchy Levels

```
M (Main/Master)
  └── GB (Global Business)
       └── BU (Business Unit)
            └── PDCL (Product Class)
                 └── Projects
                      └── Modules
```

## Rank and Unit Type Mapping

| Rank | Unit Type | Level | Description |
|------|-----------|-------|-------------|
| 1 | `org` | M | Main/Master level |
| 2 | `gb` | GB | Global Business level |
| 3 | `domain` | BU | Business Unit level |
| 4 | `sub_domain` | PDCL | Product Class level |
| 5 | `project` | Project | Project level |

## Access Control

- Each level in the hierarchy has specific access permissions
- Users can only access data within their authorized hierarchy levels
- Projects inherit permissions from their parent PDCL
- Data visibility is controlled by the hierarchy position

## Project Structure

### Project Level
- Contains multiple modules
- Has associated spaces for data storage
- Linked to specific PDCLs

### Module Level
- Lowest level of organization
- Contains actual requirements data
- Can be filtered and searched independently

## Example Hierarchy

```
M: Bosch Corporation
  └── GB: Automotive Systems
       └── BU: Powertrain Solutions
            └── PDCL: Engine Control Units
                 ├── Project: ECU_Project_2023
                 │    ├── Module: Service 11 Diagnostic Reset
                 │    ├── Module: Authentication Module
                 │    └── Module: Communication Protocol
                 └── Project: ECU_Project_2024
                      └── Module: Enhanced Security Features
```

## Configuration Storage

- Hierarchy information is stored in the `use_case_config` table
- Each project maintains its rank and unit type
- Parent-child relationships are preserved in the database

![Use Case Configuration - Project Hierarchy View](../context_files/uc_config_page_project_hierarchy.png)

## Impact on RSA Operations

1. **Data Access**: Users can only search within their authorized hierarchy
2. **Space Assignment**: Spaces are created at the project level
3. **Module Selection**: Available modules depend on selected project
4. **Base Project Selection**: Only projects within user's hierarchy are available