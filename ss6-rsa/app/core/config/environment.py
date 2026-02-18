import os
from pathlib import Path
from loguru import logger
import json
from typing import Any, Optional
from dotenv import load_dotenv

import base64
import requests
import urllib3
from urllib3.exceptions import InsecureRequestWarning
from azure.keyvault.secrets import SecretClient
from azure.identity import ClientSecretCredential


class Config:
    def __init__(self):
        self.root_path = Path(__file__).parent.parent.parent
        logger.info(f"Root path: {self.root_path}")

        # Load environment variables based on deployment mode
        self.load_env()
        self.load_all_env_variables()

        # Early certificate acquisition: triggered automatically on module import.
        # Ensures downstream services (HTTP server, clients) can reference SSL material immediately.
        self.get_ssl_cert()

    def load_env(self) -> None:
        """
        Load environment variables based on the deployment mode.

        The method checks the deployment mode (local or otherwise) and loads environment variables
        from a corresponding `.env` file if the mode is 'local'.
        """
        deployment_mode = self.get_env_var(name="deploymentMode", default="local")
        logger.info(f"Deployment mode: {deployment_mode}")

        if deployment_mode == "local":
            env_file = "config.env"
            env_path = self.root_path / env_file

            if env_path.exists():
                load_dotenv(env_path)
                logger.info(f"Environment variables loaded from {env_path}")
            else:
                logger.warning(
                    f"Environment file {env_file} not found at {self.root_path}"
                )

    @staticmethod
    def get_env_var(
        name: str, cast_type: type = str, default: Optional[Any] = None
    ) -> Any:
        """
        Fetch and cast an environment variable, with optional default.

        Args:
            name (str): The name of the environment variable.
            cast_type (type): The type to cast the environment variable value to. Default is `str`.
            default (Any, optional): The default value if the environment variable is not found. Default is `None`.

        Returns:
            Any: The value of the environment variable cast to the specified type.

        Raises:
            ValueError: If the value cannot be cast to the specified type.
        """

        value = os.getenv(name, default)
        if value is None:
            logger.warning(
                f"Environment variable '{name}' is not set. Using default: {default}"
            )
        try:
            return cast_type(value) if value else default
        except ValueError:
            logger.error(
                f"Invalid value for {name}: Expected {cast_type.__name__}, got {value}"
            )
            raise

    @staticmethod
    def parse_json_var(name: str, default: Any) -> Any:
        """
        Parse JSON environment variables.

        Args:
            name (str): The name of the environment variable.
            default (Any): The default value to return if the environment variable is not set or invalid.

        Returns:
            Any: The parsed JSON value, or the default if parsing fails or the variable is not set.
        """
        value = os.getenv(name, None)
        if not value:
            return default
        try:
            return json.loads(value)
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing JSON for {name}: {e}")
            return default

    def load_all_env_variables(self):
        """
        Load all environment variables required for the application.

        This method retrieves environment variables using the `get_env_var` and `parse_json_var` methods
        and assigns them to instance attributes. Default values are provided for some variables if they
        are not found in the environment.
        """
        # =============================================================================
        # 1. SERVER CONFIGURATION & API ENDPOINTS
        # =============================================================================

        # 1.1 Application Settings - Core server settings for the FastAPI application
        self.APPLICATION_PORT = self.get_env_var(
            "SERVICES_API_APPLICATION_PORT", int, 5001
        )
        self.APPLICATION_WORKERS = self.get_env_var("APPLICATION_WORKERS", int, 6)
        self.APPLICATION_RELOAD = self.get_env_var("APPLICATION_RELOAD", bool, True)
        self.ADMIN_API_VERSION = self.get_env_var("ADMIN_API_VERSION", str, "1.0.0")

        # 1.2 API Endpoints - URLs for various services and APIs
        self.SERVICES_API = self.get_env_var(
            "SERVICES_API", str, "https://midas-d.ai.bosch.com/services/api/v1"
        )
        self.AUTHORIZATION_URL = self.get_env_var("AUTHORIZATION_URL")
        self.DEPARTMENTS_URL = self.get_env_var("DEPARTMENTS_URL")
        self.ORCHESTRATOR_LOOKUP_API = self.get_env_var("ORCHESTRATOR_LOOKUP_API")
        self.CC_INSERT_API = self.get_env_var("CC_INSERT_API")
        self.SPACE_LOOKUP_API = self.get_env_var("SPACE_LOOKUP_API")
        self.USECASE_CONFIG_API = self.get_env_var("USECASE_CONFIG_API")

        # 1.3 File and Metadata APIs
        self.METADATA_LOOKUP_API = self.get_env_var(
            "METADATA_LOOKUP_API", str, f"{self.SERVICES_API}/metadata/lookup"
        )
        self.RAW_FILES_API = self.get_env_var(
            "RAW_FILES_API", str, f"{self.SERVICES_API}/files/download"
        )
        self.SPACE_ARTIFACTS_API = self.get_env_var(
            "SPACE_ARTIFACTS_API",
            str,
            f"{self.SERVICES_API}/spaces/{{space_id}}/artifacts",
        )
        self.UPLOAD_ARTIFACT_SPACE_API = self.get_env_var("UPLOAD_ARTIFACT_SPACE_API")

        # Space CRUD APIs
        self.SPACE_READ_API = self.get_env_var("SPACE_READ_API")
        self.SPACE_CREATE_API = self.get_env_var("SPACE_CREATE_API")
        # ===============================================================================
        # 2. AUTHENTICATION & AUTHORIZATION
        # =============================================================================

        # 2.1 Role Configuration - User roles for access control
        self.PLATFORM_ADMIN_role = self.get_env_var("PLATFORM_ADMIN_role")
        self.GB_ADMIN_role = self.get_env_var("GB_ADMIN_role")
        self.USER_role = self.get_env_var("USER_role")
        self.SUPERUSER_role = self.get_env_var("SUPERUSER_role")
        self.XC_SUPER_USER = self.get_env_var("XC_SUPER_USER", str, "poweruserxc")

        # =============================================================================
        # 3. DATABASE & TABLE CONFIGURATION
        # =============================================================================

        # 3.1 Table Configuration - Generic table configuration and lookup settings
        self.TABLE_NAME = self.get_env_var("TABLE_NAME")
        self.TABLE_FILTER_CONDITIONS = self.get_env_var("TABLE_FILTER_CONDITIONS")
        self.TABLE_RETURN_COLUMN = self.get_env_var("TABLE_RETURN_COLUMN")
        self.TABLE_ROW_ID = self.get_env_var("TABLE_ROW_ID")
        self.TABLE_ARTIFACT_NAME = self.get_env_var("TABLE_ARTIFACT_NAME")
        self.METADATA_TABLE_LOOKUP = self.get_env_var("METADATA_TABLE_LOOKUP")

        # 3.2 Specific Table Names - Names of various tables used in the application
        self.CC_SPACE_METADATA_TABLE = self.get_env_var("CC_SPACE_METADATA_TABLE")
        self.CC_USECASE_METADATA = self.get_env_var("CC_USECASE_METADATA")
        self.CC_EMB_MODEL_METADATA = self.get_env_var("CC_EMB_MODEL_METADATA")
        self.USER_TABLE = self.get_env_var("USER_TABLE", str, "users")
        self.ORG_HIERARCHY_TABLE = self.get_env_var("ORG_HIERARCHY_TABLE")
        self.USERS_PROJECTS_TABLE = self.get_env_var("USERS_PROJECTS_TABLE")
        self.PHASES_TABLE = self.get_env_var("PHASES_TABLE")
        self.RAW_ARTIFACTS_TABLE = self.get_env_var("RAW_ARTIFACTS_TABLE")
        self.USECASE_CONFIG_TABLE = self.get_env_var(
            "USECASE_CONFIG_TABLE", str, "use_case_config"
        )
        self.USECASE_METADATA_TABLE = self.get_env_var(
            "USECASE_METADATA_TABLE", str, "use_case_metadata"
        )
        self.UC_CONFIG_TABLE_NAME = self.get_env_var("UC_CONFIG_TABLE_NAME")
        self.PHASES_TABLE_NAME = self.get_env_var("PHASES_TABLE_NAME", str, "PHASES")
        self.CC_SPACE_METADATA_TABLE_NAME = self.get_env_var(
            "CC_SPACE_METADATA_TABLE_NAME"
        )
        self.ARTIFACT_TYPE_TABLE = self.get_env_var(
            "ARTIFACT_TYPE_TABLE", str, "artifact_type"
        )
        self.NODE_TYPE_TABLE_NAME = self.get_env_var("NODE_TYPE_TABLE_NAME")

        # 3.3 Metadata Keys & Column Names - Field names and keys used in metadata
        self.ID = self.get_env_var("ID")
        self.NAME = self.get_env_var("NAME")
        self.PROJECT_PATH = self.get_env_var("PROJECT_PATH")
        self.SELECTED = self.get_env_var("SELECTED")
        self.CC_SPACE_METADATA_NODE_ID = self.get_env_var("CC_SPACE_METADATA_NODE_ID")
        self.CC_SPACE_METADATA_PHASE_ID = self.get_env_var("CC_SPACE_METADATA_PHASE_ID")
        self.RESPONSE = self.get_env_var("RESPONSE")
        self.IS_PROJECT = self.get_env_var("IS_PROJECT")
        self.METADATA = self.get_env_var("METADATA")

        # =============================================================================
        # 4. RSA (REQUIREMENT SIMILARITY ANALYSIS) CONFIGURATION
        # =============================================================================

        # 4.1 Use Case & Context Settings - Configuration for RSA use cases
        self.USECASE_RSA = self.get_env_var("USECASE_RSA")
        self.USECASE_RSA_SYS_1 = self.get_env_var("USECASE_RSA_SYS_1")
        self.USE_CASE_CONFIG = self.get_env_var("USE_CASE_CONFIG")
        self.RETRIEVE_TOP_CONTEXTS = self.get_env_var("RETRIEVE_TOP_CONTEXTS")
        self.SPACE_LOOKUP = self.get_env_var("SPACE_LOOKUP")
        self.CONTEXT_LIST = self.get_env_var("CONTEXT_LIST")

        # 4.2 RSA Field Names - Field names for requirement data
        self.RSA_REQ_ID = self.get_env_var("RSA_REQ_ID")
        self.RSA_MODULE = self.get_env_var("RSA_MODULE")
        self.RSA_TEXT = self.get_env_var("RSA_TEXT")
        self.RSA_BASE_PROJECTS = self.get_env_var("RSA_BASE_PROJECTS")
        self.RSA_ADDITIONAL_TEXT = self.get_env_var("RSA_ADDITIONAL_TEXT")

        # 4.3 Requirement Field Keys - Keys for requirement data
        self.REQ_ID = self.get_env_var("REQ_ID")
        self.REQ_MODULE = self.get_env_var("REQ_MODULE")
        self.REQ_TEXT = self.get_env_var("REQ_TEXT")
        self.REQ_ADDITIONAL_TEXT = self.get_env_var("REQ_ADDITIONAL_TEXT")

        # 4.4 Current File Requirement Settings - Settings for current file requirements
        self.REQ_COLUMN_CURRENT = self.get_env_var("REQ_COLUMN_CURRENT")
        self.REQ_ID_COLUMN_CURRENT = self.get_env_var("REQ_ID_COLUMN_CURRENT")
        self.REQ_ADDITIONAL_COLUMN_CURRENT = self.get_env_var(
            "REQ_ADDITIONAL_COLUMN_CURRENT"
        )

        # 4.5 Constants for RSA Configuration
        self.CONSTANTS = self.get_env_var("CONSTANTS")
        self.CONSTANTS_REQ_ID_COLUMN = self.get_env_var("CONSTANTS_REQ_ID_COLUMN")
        self.CONSTANTS_REQ_COLUMN = self.get_env_var("CONSTANTS_REQ_COLUMN")
        self.CONSTANTS_MODULE_COLUMN = self.get_env_var("CONSTANTS_MODULE_COLUMN")
        self.CONSTANTS_INLINKS = self.get_env_var("CONSTANTS_INLINKS")

        # 4.6 Phase Settings - Configuration for phases
        self.SYS_1_RANK = self.get_env_var("SYS_1_RANK", int, 1)
        self.SYS1_REQ_PHASE = self.get_env_var("SYS1_REQ_PHASE")
        self.SYS_2_RANK = self.get_env_var("SYS_2_RANK", int, 2)
        self.SYS2_REQ_PHASE = self.get_env_var("SYS2_REQ_PHASE")
        self.PHASE_ID = self.get_env_var("PHASE_ID")
        self.PHASE_NAME = self.get_env_var("PHASE_NAME")
        self.FIELDS = self.get_env_var("FIELDS")

        # 4.7 RSA Config Keys - Keys for RSA configuration
        self.REQUIREMENT = self.get_env_var("REQUIREMENT")
        self.RSA_CONFIG_EXISTS = self.get_env_var("RSA_CONFIG_EXISTS")
        self.USECASE_NAME = self.get_env_var("USECASE_NAME", str, "RSA")
        self.NODE_ID = self.get_env_var("NODE_ID")
        self.INPUT_DICT = self.get_env_var("INPUT_DICT")
        self.MODIFIED_BY = self.get_env_var("MODIFIED_BY")
        self.CONFIG_DESCRIPTION = self.get_env_var("CONFIG_DESCRIPTION")
        self.USECASE_CONFIG_ID = self.get_env_var("USECASE_CONFIG_ID")
        self.PROJECT_LANGUAGES = self.get_env_var(
            "PROJECT_LANGUAGES", str, "project_languages"
        )

        # 4.8 System Types
        self.SOFTWARE_SYSTEM_TYPE = self.get_env_var("SOFTWARE_SYSTEM_TYPE")
        self.SW_PRODUCT_ARTIFACT_TYPE = self.get_env_var(
            "SW_PRODUCT_ARTIFACT_TYPE", str, "Product Artifacts"
        )
        self.SW_STANDARD_TYPE = self.get_env_var("SW_STANDARD_TYPE", str, "Standards")

        # 4.9 Base Project Settings - Configuration for base projects
        self.BASE_PROJECT = self.get_env_var("BASE_PROJECT")
        self.BASE_PROJECT_NAME = self.get_env_var("BASE_PROJECT_NAME")
        self.BASE_PROJECT_ID = self.get_env_var("BASE_PROJECT_ID")
        self.BASE_PROJECT_NAME_OUTPUT = self.get_env_var("BASE_PROJECT_NAME_OUTPUT")

        # 4.10 INLINKS Configuration
        self.INLINK_COLUMNS = self.parse_json_var(
            "INLINK_COLUMNS",
            default=[
                "Linked_Internal_Requirement_Path",
                "Linked_Internal_Requirement_URL",
                "Linked_Internal_Requirement_DoorsUUID",
                "Stakeholder_Requirement_Path",
                "Stakeholder_Requirement_URL",
                "Stakeholder_Requirement_DoorsUUID",
            ],
        )

        # 4.11 Import Tags - Tags for importing data
        self.INFO = self.get_env_var("INFO")
        self.CREATE = self.get_env_var("CREATE")
        self.REFERENCE = self.get_env_var("REFERENCE")

        # 4.12 UI Column Mapping - Mapping of fields to headers for UI display
        self.COLUMN_MAPPING_UI = self.parse_json_var(
            "COLUMN_MAPPING_UI",
            default=[
                {"field": "requirement_id_new", "header": "requirement_id"},
                {"field": "requirement_id_old", "header": "requirement_id_reference"},
                {"field": "requirement_new_tags", "header": "Object_Text"},
                {"field": "requirement_base_tags", "header": "Object_Text_reference"},
                {
                    "field": "in_context_similarity_score",
                    "header": "RSA_Similarity Score",
                },
                {"field": "category", "header": "RSA_Category"},
            ],
        )

        # 4.13 Required Column Mappings - Required columns for requirement file validation
        self.REQUIRED_COLUMN_MAPPINGS = self.parse_json_var(
            "REQUIRED_COLUMN_MAPPINGS", default=["requirement_id", "requirement"]
        )

        # =============================================================================
        # 5. ML & VECTOR SEARCH CONFIGURATION
        # =============================================================================

        # 5.1 Models - ML model configuration
        self.LLM = self.get_env_var("LLM")
        self.LLM_DEPLOYMENT_NAME = self.get_env_var("LLM_DEPLOYMENT_NAME")
        self.LLM_VARIANT = self.get_env_var("LLM_VARIANT")
        self.RSA_EMB_MODEL = self.get_env_var("RSA_EMB_MODEL")
        self.EMBEDDING_MODEL_JINA = self.get_env_var("EMBEDDING_MODEL_JINA")

        # LLM Configuration Parameters
        self.LLM_TEMPERATURE = self.get_env_var("LLM_TEMPERATURE", float, 0.0)
        self.LLM_TOP_P = self.get_env_var("LLM_TOP_P", float, 1.0)

        # 5.2 Vector Search Settings - Settings for vector-based similarity search
        self.VS_QUESTION = self.get_env_var("VS_QUESTION")
        self.VS_TOPK = self.get_env_var("VS_TOPK")
        self.VS_SPACE_IDS = self.get_env_var("VS_SPACE_IDS")
        self.VS_UC_ID = self.get_env_var("VS_UC_ID")
        self.VS_MODEL_ID = self.get_env_var("VS_MODEL_ID")
        self.VS_VS_COL = self.get_env_var("VS_VS_COL")
        self.VS_BM25_FLAG = self.get_env_var("VS_BM25_FLAG")
        self.VS_FETCHK = self.get_env_var("VS_FETCHK")
        self.VS_METADATA_FILTER = self.get_env_var("VS_METADATA_FILTER")
        self.VS_COSINE_SCORE = self.get_env_var("VS_COSINE_SCORE")

        # 5.3 Space Info - Vector space configuration
        self.REQUIREMENT_SPACE = self.get_env_var("REQUIREMENT_SPACE")
        self.SPACE_ID = self.get_env_var("SPACE_ID")
        self.VECTOR_STORE_COL = self.get_env_var("VECTOR_STORE_COL")
        self.MODEL_ID = self.get_env_var("MODEL_ID")
        self.TASK_ADAPTOR_TYPE = self.get_env_var("TASK_ADAPTOR_TYPE")

        # 5.4 Task Mapping Configuration
        self.TASK_MAPPING_TEXT_MATCHING = self.get_env_var("TASK_MAPPING_TEXT_MATCHING")
        self.TASK_MAPPING = {
            self.USECASE_RSA: self.get_env_var(
                "TASK_MAPPING_TEXT_MATCHING", str, "text-matching"
            )
        }

        # =============================================================================
        # 6. AZURE & CLOUD STORAGE CONFIGURATION
        # =============================================================================

        # 6.1 Azure Core Configuration - Load from config.env dynamically
        self.AZURE_SUBSCRIPTION_ID = self.get_env_var("AZURE_SUBSCRIPTION_ID")
        self.AZURE_RESOURCE_GROUP = self.get_env_var("AZURE_RESOURCE_GROUP")
        self.AZURE_DATA_FACTORY_NAME = self.get_env_var("AZURE_DATA_FACTORY_NAME")
        self.KEY_VAULT_URL = self.get_env_var("KEY_VAULT_URL")
        self.USERLIST_TENANT_ID = self.get_env_var("USERLIST_TENANT_ID")
        self.ADF_CLIENT_ID = self.get_env_var("ADF_CLIENT_ID")
        self.ADF_CLIENT_SECRET = self.get_env_var("ADF_CLIENT_SECRET")
        self.PIPELINE_NAME = self.get_env_var("PIPELINE_NAME")

        # 6.2 Azure Storage Configuration - Legacy storage settings (deprecated)
        self.AZURE_STORAGE_CONNECTION_STRING = self.get_env_var(
            "AZURE_STORAGE_CONNECTION_STRING",
            str,
            "DefaultEndpointsProtocol=https;AccountName=rsastorage;AccountKey=your-account-key;EndpointSuffix=core.windows.net",
        )
        self.AZURE_STORAGE_CONTAINER_NAME = self.get_env_var(
            "AZURE_STORAGE_CONTAINER_NAME", str, "rsa-container"
        )
        self.AZURE_REQUIREMENT_PIPELINE_NAME = self.get_env_var(
            "AZURE_REQUIREMENT_PIPELINE_NAME", str, "requirements-processing-pipeline"
        )

        self.AZURE_BLOB_CONTAINER_NAME = self.get_env_var("AZURE_BLOB_CONTAINER_NAME")
        self.AZURE_BLOB_CONNECTION_STRING = self.get_env_var(
            "AZURE_BLOB_CONNECTION_STRING"
        )

        # Set container name for easy access
        self.AZURE_STORAGE_CONTAINER_NAME = self.AZURE_BLOB_CONTAINER_NAME

        # =============================================================================
        # 7. MICROSOFT GRAPH API CONFIGURATION (For Custom Notification Service)
        # =============================================================================

        # 7.1 Microsoft Graph API Authentication
        self.CLIENT_KEY = self.get_env_var("CLIENT_KEY")
        self.CLIENT_ID = self.get_env_var("CLIENT_ID")
        self.SCOPE = self.get_env_var("SCOPE")
        self.URI_SENDER_CC_DETAILS = self.get_env_var(
            "URI_SENDER_CC_DETAILS",
            str,
        )
        self.GENERATE_TOKEN_URL = self.get_env_var("GENERATE_TOKEN_URL")
        self.AUTHENTICATION_DECODE = self.get_env_var(
            "AUTHENTICATION_DECODE",
            str,
            "https://midas-d.ai.bosch.com/security/api/v1/tokens/decode",
        )
        # MiDAS constants
        self.PJ_MIDAS = self.get_env_var("PJ_MIDAS", str, "PJ-MiDAS")
        self.MIDAS_NTID = self.get_env_var("MIDAS_NTID", str, "ijb3kor")

        # Langfuse configuration
        self.LANGFUSE_HOST = self.get_env_var("LANGFUSE_HOST")
        self.LANGFUSE_PUBLIC_KEY = self.get_env_var("LANGFUSE_PUBLIC_KEY_VAULT")
        self.LANGFUSE_SECRET_KEY = self.get_env_var("LANGFUSE_SECRET_KEY_VAULT")

    def _bypass_ssl_for_az_kv(self):
        urllib3.disable_warnings(InsecureRequestWarning)

        original_send = requests.Session.send

        def send_no_verify(*args, **kwargs):
            kwargs["verify"] = False
            return original_send(*args, **kwargs)

        requests.Session.send = send_no_verify

    def get_ssl_cert(self):
        """
        Retrieve the SSL certificate from Azure Key Vault.
        """
        self.deployment_mode = self.get_env_var(name="deploymentMode", default="local")

        # Skip SSL certificate download during test execution
        import sys

        if "pytest" in sys.modules or os.getenv("PYTEST_CURRENT_TEST"):
            logger.info("Running in test mode - skipping SSL certificate download")
            return

        if self.deployment_mode == "local":
            self._bypass_ssl_for_az_kv()
        CERT_DIR = "./core/config/certs/"
        CERT_FILENAME = "ssl_cert.pem"
        OUTPUT_FILE = os.path.join(CERT_DIR, CERT_FILENAME)

        # Create directory if it doesn't exist
        os.makedirs(CERT_DIR, exist_ok=True)

        # Check if the file already exists
        if not os.path.exists(OUTPUT_FILE):
            logger.info("Downloading SSL certificate from Azure Key Vault")
            credential = ClientSecretCredential(
                tenant_id=os.getenv("USERLIST_TENANT_ID"),
                client_id=os.getenv("ADF_CLIENT_ID"),
                client_secret=os.getenv("ADF_CLIENT_SECRET"),
            )
            vault_client = SecretClient(
                vault_url=os.getenv("KEY_VAULT_URL"), credential=credential
            )

            ssl_cert_key = base64.b64decode(
                vault_client.get_secret(os.getenv("SSL_CERTIFICATE_SECRET_NAME")).value
            )

            with open(OUTPUT_FILE, "wb") as f:
                f.write(ssl_cert_key)


try:
    env = Config()
except Exception as e:
    logger.exception(f"Error initializing configuration: {str(e)}")
    raise

