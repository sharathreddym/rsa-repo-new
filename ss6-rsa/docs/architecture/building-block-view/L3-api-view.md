## RSA API Overview

The APIs in the `routes` folder are organized into different routers, each handling specific functionalities related to requirement similarity and contextual embeddings. Below is an overview of the key APIs:

### Health API

- **Endpoint:** `/health`
  - **Method:** GET
  - **Description:** Initializes and checks the subsystem status.

### Base Projects API

- **Endpoint:** `/rsa/ss6/v1/base-projects`
  - **Method:** GET
  - **Description:** Retrieves the list of base projects for a given `args.uc_id`.

### Modules API

- **Endpoint:** `/rsa/ss6/v1/modules/{ucid}`
  - **Method:** GET
  - **Description:** Fetches the modules associated with a given `args.uc_id` and `baseProject`.

### Attributes API

- **Endpoint:** `/rsa/ss6/v1/attributes/{ucid}`
  - **Method:** GET
  - **Description:** Retrieves requirement attributes for a given `args.uc_id` and `baseProject`.

### Current Requirements API

- **Endpoint:** `/rsa/ss6/v1/requirements`
  - **Method:** GET
  - **Description:** Retrieves the current requirements for a given `args.file`.

### Similar Requirements API

- **Endpoint:** `/rsa/ss6/v1/similar-requirements`
  - **Method:** POST
  - **Description:**
    - Finds similar requirements based on an input requirement, project, and threshold.
    - Utilizes orchestration embeddings and top-context retrieval.
    - Queries the LLM to compute contextual similarity scores.
  - **Request Body:**
    - `requirement`: str (input requirement text)
    - `ucid`: str (use case ID)
    - `modules`: list (relevant modules)
    - `baseProjects`: list (list of base projects)
    - `threshold`: float (similarity threshold value)
    - `attributes`: list (additional requirement attributes)

### Context Retrieval API

- **Endpoint:** `/retrieve-top-contexts`
  - **Method:** POST
  - **Description:** Retrieves top contexts from the context catalogue for a given use case and module.
  - **Request Body:**
    - `usecase_name`: str
    - `module_name`: str
    - `ucqlent`: str (context length parameter)
    - `top_k`: int (number of top results)
    - `space_id`: int (retrieval space ID)
    - `meta_data_filter`: str (filtering criteria)

### Space Lookup API

- **Endpoint:** `/space-lookup`
  - **Method:** POST
  - **Description:** Queries the requirement table based on given `space_id` and filtering conditions.
  - **Request Body:**
    - `space_id`: int
    - `return_columns`: list
    - `filter_conditions`: list

### LLM Completion API

- **Endpoint:** `/llm/completionhub`
  - **Method:** POST
  - **Description:** Queries the LLM with a structured prompt to compute contextual similarity scores.
  - **Request Body:**
    - `prompt`: str (formatted text input for LLM processing)

### Similarity Analysis Output

- The final output of the similarity analysis is computed based on the LLM response and the defined threshold. Attributes are appended to refine results.

## Swagger URL

The API documentation for the RSA services can be accessed at:
[Swagger Documentation](https://midas-d.ai.bosch.com/sys_rsa/ss6/docs)


