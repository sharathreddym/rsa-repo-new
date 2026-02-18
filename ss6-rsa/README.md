# RSA_SS6_Backend

# RSA SS6 Backend

This repository contains the backend services for the RSA SS6 project. It is built using FastAPI and follows a modular structure for different functionalities.

## Table of Contents

- [Endpoints](#endpoints)
- [Custom Notification API](#custom-notification-api)
- [Setup Instructions](#setup-instructions)
- [Running the Application](#running-the-application)
- [Testing](#testing)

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

## Custom Notification API

The Custom Notification API allows sending email notifications to specified recipients without depending on the SS5 API. It supports both plain text and HTML formatted emails with hyperlinks and styled buttons.

### Send Custom Email Notification

- **URL:** `/rsa/ss6/v1/notification/send-email`
- **Method:** `POST`
- **Request Body:**

  ```json
  {
    "subject": "Notification Subject",
    "message": "<h2>This is the content of the notification message</h2><p>With <strong>HTML</strong> formatting support!</p>",
    "recipients": ["recipient1@example.com", "recipient2@example.com"],
    "cc_recipients": ["cc1@example.com"],
    "priority": "normal",
    "is_html": true,
    "resource_url": "https://example.com/resource/123",
    "resource_text": "View Resource",
    "include_footer": true
  }
  ```
  
  **Required Fields:**
  - `subject`: The email subject
  - `message`: The email message content (can contain HTML if `is_html` is true)
  - `recipients`: List of email addresses to send the notification to
  
  **Optional Fields:**
  - `cc_recipients`: List of CC email addresses
  - `priority`: Priority level ("normal", "high", "low")
  - `is_html`: Whether to treat the message as HTML (default: true)
  - `resource_url`: URL to a resource to include as a button/link
  - `resource_text`: Text to display for the resource button/link (default: "View Resource")
  - `include_footer`: Whether to include the standard footer (default: true)

- **Response:**

  ```json
  {
    "status": "success",
    "message": "Notification sent successfully",
    "details": {
      "recipients": 2,
      "cc_recipients": 1,
      "subject": "Notification Subject",
      "html_format": true
    }
  }
  ```
- **Description:** Sends a custom email notification to the specified recipients using Microsoft Graph API. Supports HTML formatting with hyperlinks, styled buttons, and formatted content.

### Configuration

To use the Custom Notification API, the following environment variables must be set in the `config.env` file:

- `MS_GRAPH_CLIENT_ID`: Azure AD application client ID
- `MS_GRAPH_CLIENT_SECRET`: Azure AD application client secret
- `MS_GRAPH_TENANT_ID`: Azure AD tenant ID
- `MS_GRAPH_SENDER_EMAIL`: Email address to be used as the sender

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

1. Create and activate a virtual environment:

   ```sh
   python -m venv rsa-VENV
   source `rsa-venv\Scripts\activate`
   ```

1. Install the required dependencies:

   ```sh
   pip install -r requirements.txt
   ```

## Running the Application

1. Start the FastAPI application:

   ```sh
   python app/appmain.py
   ```

1. Open your browser and navigate to `http://localhost:5001/rsa/ss6/docs` to access the Swagger UI.

