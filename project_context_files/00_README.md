# RSA Use Case Configuration Documentation

## Overview
This folder contains structured documentation for the RSA (Requirements Similarity Analysis) Use Case Configuration system used in the MiDAS platform.

## Document Structure

### Core Concepts
1. **[01_field_mappings.md](01_field_mappings.md)** - How RSA fields are mapped to data columns
2. **[03_organization_hierarchy.md](03_organization_hierarchy.md)** - Project hierarchy and access control
3. **[04_space_management.md](04_space_management.md)** - Space creation and data storage

### API Documentation
4. **[02_api_endpoints.md](02_api_endpoints.md)** - Complete API endpoint reference
5. **[07_api_flows.md](07_api_flows.md)** - Step-by-step API flow examples

### Configuration
6. **[05_configuration_flow.md](05_configuration_flow.md)** - How to configure RSA projects
7. **[08_env_variables_reference.md](08_env_variables_reference.md)** - Quick reference for all environment variables

### Technical Reference
8. **[06_technical_details.md](06_technical_details.md)** - System architecture and implementation details
9. **[09_images_reference.md](09_images_reference.md)** - Reference guide for all UI screenshots and diagrams
10. **[10_complete_example_flow.md](10_complete_example_flow.md)** - Complete walkthrough example using test-july19-ref project

## Quick Start

To understand the RSA system:
1. Start with [Field Mappings](01_field_mappings.md) to understand core concepts
2. Review [Configuration Flow](05_configuration_flow.md) for setup process
3. Check [API Endpoints](02_api_endpoints.md) for integration
4. Refer to [Technical Details](06_technical_details.md) for implementation

## Key Features

### Field Mapping System
- Configurable mapping of ID, Module Name, and Description fields
- Dynamic column selection from uploaded data
- Flexible configuration storage

### Hierarchical Organization
- M → GB → BU → PDCL → Projects → Modules
- Role-based access control
- Inherited permissions

### Space Management
- Multiple spaces per project (SYS.1, SYS.2, SWE.1, etc.)
- Artifact upload and tracking
- Metadata configuration

### Similarity Analysis
- Vector-based similarity search
- Configurable thresholds
- Attribute-based filtering
- Multi-language support

## Common Use Cases

1. **Setting up a new RSA project**
   - Create project in GB Admin
   - Upload requirements to space
   - Configure field mappings
   - Enable similarity search

2. **Finding similar requirements**
   - Select base projects
   - Choose modules to search
   - Set similarity threshold
   - Apply attribute filters

3. **Managing multiple projects**
   - Configure shared field mappings
   - Set up cross-project search
   - Maintain consistent naming

## Environment Setup

The system uses environment variables defined in `config.env`. Key configurations:
- API endpoints
- Database tables
- Field mappings
- Authentication roles

For detailed environment variable reference, see [Environment Variables Reference](08_env_variables_reference.md).

## Support

For issues or questions:
- Check the technical documentation
- Review API flow examples
- Verify environment configuration
- Ensure proper authentication roles