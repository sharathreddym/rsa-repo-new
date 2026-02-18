# RSA SS6 Backend

This repository contains the backend services for the RSA SS6 project. It is built using FastAPI and follows a modular structure for different functionalities.

## Table of Contents

-[Endpoints](#endpoints)

-[Setup Instructions](#setup-instructions)

-[Running the Application](#running-the-application)

-[Testing](#testing)

## Endpoints

### Health Check

- **URL:** `/rsa/ss6/v1/health`
- **Method:** `GET`
- **Description:** Check if the service is running.

### Base Projects

- **URL:** `/rsa/ss6/v1/base-projects`
- **Method:** `GET`
- **Parameters:**
  - `uc_id` (str): The unique identifier for the use case.
- **Description:** Get the base projects for a given use case.

### Modules

- **URL:** `/rsa/ss6/v1/modules`
- **Method:** `GET`
- **Parameters:**
  - `uc_id` (str): The unique identifier for the use case.
- **Description:** Get the modules for a given use case.

### Attributes

- **URL:** `/rsa/ss6/v1/attributes`
- **Method:** `GET`
- **Parameters:**
  - `uc_id` (str): The unique identifier for the use case.
- **Description:** Get the attributes for a given use case.

### Requirements

- **URL:** `/rsa/ss6/v1/requirements`
- **Method:** `GET`
- **Parameters:**
  - `file` (UploadFile): The Excel file containing requirements.
- **Description:** Get the requirements from an uploaded Excel file.

### Similar Requirements

- **URL:** `/rsa/ss6/v1/similar-requirements`
- **Method:** `POST`
- **Body:**
  - `requirement_group` (RequirementGroup): The requirement group data model.
- **Description:** Get the similar requirements for a given requirement group.

## SYS.1 Support and API Versioning

### What’s New?
- **v1 Endpoints:** Serve SYS.2 Requirements Analysis (existing functionality).
- **v2 Endpoints:** Serve SYS.1 Requirements Elicitation (new functionality).

### How to Select SYS.1 Phase
- Use the `/rsa/ss6/v2/gb-admin/...` endpoints for all SYS.1-related operations.
- The backend automatically uses SYS.1 phase constants and logic for these endpoints.

### Changes for Users/Developers
- No changes needed for SYS.2 usage; continue using v1 endpoints.
- For SYS.1, switch to v2 endpoints as documented above.
- Request/response formats remain consistent, but data will be filtered and processed for SYS.1.

See api endpoints for details and usage examples.

## Setup Instructions

### Prerequisites

- Python 3.8+
- Docker (for containerized deployment)
- Kubernetes (for orchestration)

### Installation

1. Clone the repository:

```sh
git clone https://github.boschdevcloud.com/MiDAS/RSA_SS6_Backend.git
cd ss6-rsa
```

2. Create and activate a virtual environment:

```sh
python -m venv rsa-VENV
source `rsa-venv\Scripts\activate`
```

3. Install the required dependencies:

```sh
pip install -r requirements.txt
```

## Running the Application

1. Start the FastAPI application:

```sh
python app/appmain.py
```

2. Open your browser and navigate to `http://localhost:5001/rsa/ss6/docs` to access the Swagger UI.

