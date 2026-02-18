# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Documentation Navigation

### 📚 Additional Documentation
For detailed documentation about the RSA system, please refer to:
- **[Project Context Documentation](project_context_files/00_README.md)** - Comprehensive guide covering:
  - [Field Mappings](project_context_files/01_field_mappings.md) - How RSA fields are mapped to data columns
  - [API Endpoints](project_context_files/02_api_endpoints.md) - Complete API endpoint reference
  - [Organization Hierarchy](project_context_files/03_organization_hierarchy.md) - Project hierarchy and access control
  - [Space Management](project_context_files/04_space_management.md) - Space creation and data storage
  - [Configuration Flow](project_context_files/05_configuration_flow.md) - How to configure RSA projects
  - [Technical Details](project_context_files/06_technical_details.md) - System architecture and implementation
  - [API Flows](project_context_files/07_api_flows.md) - Step-by-step API flow examples
  - [Environment Variables Reference](project_context_files/08_env_variables_reference.md) - Quick reference for all env vars
  - [Images Reference](project_context_files/09_images_reference.md) - UI screenshots and diagrams guide
  - [Complete Example Flow](project_context_files/10_complete_example_flow.md) - Walkthrough using test-july19-ref project

## Common Development Commands

### About the Project

This project is a Requirement Similarity Assist (RSA) backend service. Here's what it does:

  Main Purpose

  The RSA system helps engineers and product teams find similar requirements across different projects to avoid duplication and ensure consistency in software development.

  Key Functionality

  1. Requirement Similarity Analysis
    - Compares new requirements against existing requirements in reference projects
    - Uses both vector embeddings (semantic similarity) and LLM-based analysis
    - Provides similarity scores and highlights specific differences between requirements
    - Categorizes matches as High/Medium/Low similarity
  2. Requirement Import & Processing
    - Accepts Excel files containing requirements
    - Extracts requirements with configurable attributes (ID, Module, Description, etc.)
    - Supports filtering by specific modules and base projects
  3. Intelligent Comparison
    - Uses embedding models (like Jina embeddings) for semantic search
    - Employs LLM prompts to identify specific word/phrase differences
    - Provides highlighted text showing exactly what differs between similar requirements
  4. Configuration Management
    - Allows admins to configure spaces, projects, and analysis parameters
    - Manages which reference projects to search against
    - Configures similarity thresholds and search parameters

  Use Case Example

  When an engineer writes a new requirement like "The system shall respond within 5 seconds", the RSA system can find existing similar requirements like "The system shall respond within 3 seconds" from
  previous projects, helping to:
  - Avoid redundant work
  - Maintain consistency across projects
  - Learn from previous implementations
  - Identify potential conflicts or improvements

  The system is particularly useful in large organizations with multiple projects where requirement reuse and consistency are important.



### Local Development
```bash
# Setup virtual environment
python -m venv rsa-venv
source rsa-venv/Scripts/activate  # Windows
# or
source rsa-venv/bin/activate      # Linux/Mac

# Install dependencies
cd ss6-rsa/app
pip install -r requirements.txt

# Run the application locally
python appmain.py
```

The application runs on `http://localhost:5001` with Swagger UI available at `/rsa/ss6/docs`.

### Testing
```bash
# Run tests (from project root or ss6-rsa directory)
pytest tests/unit/

# Run tests with coverage
pytest tests/unit/ --cov=app --cov-report=html
```

Tests are organized in `ss6-rsa/tests/unit/` with separate directories for `gb_admin` and `user_flow` modules.

### Docker Development
```bash
# Build Docker image
docker build -t rsa-ss6-backend ./ss6-rsa

# Run container
docker run -p 5001:5001 rsa-ss6-backend
```

## High-Level Architecture

### Core Structure
- **FastAPI Framework**: RESTful API with automatic OpenAPI documentation
- **Modular Service Architecture**: Clear separation between API, services, and utilities
- **Environment-Driven Configuration**: Multi-environment support (dev, qa, sandbox, prod)

### Key Modules
- **`api/v1/user_flow/`**: Main requirement similarity analysis endpoints
- **`api/v1/gb_admin/`**: Administrative functions and configuration management
- **`services/`**: Business logic layer with authentication and core processing
- **`core/config/`**: Centralized environment and configuration management
- **`common/`**: Shared utilities, middleware, and cross-cutting concerns

### Domain Focus
This is a **Requirement Similarity Analysis (RSA)** system for automotive engineering:
- Analyzes similarity between requirements using AI/ML
- Integrates with DOORS, Confluence, and other enterprise tools
- Supports vector-based similarity matching and LLM-powered comparison
- Handles Excel file processing and multi-project requirement management

### External Dependencies
- **Azure Blob Storage**: File storage and caching
- **Vector Databases**: Similarity search using embeddings
- **LLM Services**: AI-powered requirement analysis
- **DOORS Integration**: Requirements management system

### Configuration
- Environment variables defined in `config.env`
- Base URL configurations in `base_url_*.json` files
- LLM prompts in `prompts.yaml`
- Version tracking in `VERSION.json`

### Authentication & Security
- Token-based authentication with role validation
- Three role levels: Platform Admin, GB Admin, User
- Custom middleware for response formatting and CORS

## CI/CD & Deployment

### GitHub Actions Workflows
- **Development**: Automatic builds on pushes to `develop` branch
- **Testing**: Comprehensive test suite with coverage reporting
- **Multi-Environment**: Support for dev, qa, sandbox, and production deployments
- **Security**: CodeQL analysis for vulnerability scanning

### Docker Deployment
- Uses Python 3.11-slim base image
- Runs with uvicorn server (6 workers)
- Exposes port 5001
- Health check endpoint: `/rsa/ss6/v1/health`

## Development Guidelines

### Code Organization
- Follow the existing modular structure when adding new features
- Use the service layer pattern for business logic
- Implement proper error handling with custom decorators
- Add comprehensive logging using Loguru

### Testing Strategy
- Write unit tests for both `gb_admin` and `user_flow` modules
- Use pytest framework with coverage reporting
- Test configuration changes in multiple environments

### Configuration Management
- Add new environment variables to `config.env`
- Update base URL mappings for environment-specific endpoints
- Follow the existing pattern for service URL configuration