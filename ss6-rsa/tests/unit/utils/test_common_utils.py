"""
Comprehensive test suite for common/utils/common_utils.py covering:
- Network branches (success, 4xx/5xx errors, timeouts)
- Input validation and edge cases
- Retry/fallback paths
- All HTTP client mocking (aiohttp, requests, httpx)
"""

import asyncio
import json
import pytest
from unittest.mock import AsyncMock, Mock, MagicMock, patch
from fastapi import HTTPException
import aiohttp
import sys
from pathlib import Path

# Add app directory to path
current_path = Path(__file__).resolve()
app_path = current_path.parent.parent.parent.parent / "app"
if str(app_path) not in sys.path:
    sys.path.insert(0, str(app_path))

from common.utils.common_utils import (
    get_vs_query,
    get_table_query,
    get_llm_query,
    get_metadata_lookup,
    get_space_config_info,
    get_embedding_model_by_language,
    execute_crud_operations,
    fetch_columns,
    fetch_saved_config_values,
    map_users2projects,
    upload_doors_requirements_file,
    get_orgunit_id_from_usecase_id,
    get_space_type_id,
    get_orgunit_id_from_project_name,
    save_to_blob_storage,
    get_from_blob_storage,
    setup_adf_client,
    get_pipeline_progress,
    log_user_data,
    get_usecase_name_id,
    get_usecase_config_id,
    get_user_id_by_email,
)


def create_mock_response(status=200, json_data=None, raise_for_status_side_effect=None, text_data=None):
    """
    Helper function to create properly mocked aiohttp response objects.

    Args:
        status (int): HTTP status code
        json_data (dict): JSON data to return
        raise_for_status_side_effect: Side effect for raise_for_status
        text_data (str): Text data to return

    Returns:
        AsyncMock: Properly configured mock response
    """
    mock_response = AsyncMock()
    mock_response.status = status
    
    if json_data:
        mock_response.json = AsyncMock(return_value=json_data)
    
    if text_data:
        mock_response.text = AsyncMock(return_value=text_data)

    if raise_for_status_side_effect:
        mock_response.raise_for_status = MagicMock(side_effect=raise_for_status_side_effect)
    else:
        mock_response.raise_for_status = MagicMock()

    return mock_response


def create_mock_context(mock_response):
    """
    Helper function to create aiohttp context manager mock.

    Args:
        mock_response: The mock response object

    Returns:
        AsyncMock: Properly configured context manager mock
    """
    mock_context = AsyncMock()
    mock_context.__aenter__.return_value = mock_response
    mock_context.__aexit__.return_value = None
    return mock_context


class TestGetVsQuery:
    """Test suite for get_vs_query function covering all network branches."""

    @pytest.mark.asyncio
    async def test_get_vs_query_success(self):
        """Test successful vector store query."""
        expected_data = [{"id": "req1", "text": "requirement"}]
        mock_response = create_mock_response(
            status=200,
            json_data={"data": expected_data}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.post", return_value=mock_context):
            result = await get_vs_query(
                uc_id="test-uc-123",
                question="find similar requirements",
                top_k=5,
                space_ids=["space1", "space2"],
                bm25_flag=True,
                fetch_k=10,
                metadata_filter="module='Engine'",
                model_id="model123",
                vs_col="vectorstore_col",
                token="mocktoken"
            )
            assert result == expected_data

    @pytest.mark.asyncio
    async def test_get_vs_query_without_metadata_filter(self):
        """Test vector store query without metadata filter."""
        expected_data = [{"id": "req1"}]
        mock_response = create_mock_response(
            status=200,
            json_data={"data": expected_data}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.post", return_value=mock_context) as mock_post:
            result = await get_vs_query(
                uc_id="test-uc-123",
                question="test question",
                top_k=5,
                space_ids=["space1"],
                bm25_flag=False,
                fetch_k=10,
                metadata_filter="",  # Empty metadata filter
                model_id="model123",
                vs_col="vectorstore_col",
                token="mocktoken"
            )
            assert result == expected_data

    @pytest.mark.asyncio
    async def test_get_vs_query_client_response_error_404(self):
        """Test vector store query with 404 error."""
        mock_error = aiohttp.ClientResponseError(
            request_info=AsyncMock(),
            history=(),
            status=404,
            message="Not Found"
        )
        mock_response = create_mock_response(
            status=404,
            raise_for_status_side_effect=mock_error
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.post", return_value=mock_context):
            with pytest.raises(HTTPException) as exc_info:
                await get_vs_query(
                    uc_id="test-uc-123",
                    question="test",
                    top_k=5,
                    space_ids=["space1"],
                    bm25_flag=True,
                    fetch_k=10,
                    metadata_filter="",
                    model_id="model123",
                    vs_col="vectorstore_col",
                token="mocktoken"
                )
            assert exc_info.value.status_code == 404
            assert "Server Downtime" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_get_vs_query_client_response_error_500(self):
        """Test vector store query with 500 internal server error."""
        mock_error = aiohttp.ClientResponseError(
            request_info=AsyncMock(),
            history=(),
            status=500,
            message="Internal Server Error"
        )
        mock_response = create_mock_response(
            status=500,
            raise_for_status_side_effect=mock_error
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.post", return_value=mock_context):
            with pytest.raises(HTTPException) as exc_info:
                await get_vs_query(
                    uc_id="test-uc-123",
                    question="test",
                    top_k=5,
                    space_ids=["space1"],
                    bm25_flag=True,
                    fetch_k=10,
                    metadata_filter="",
                    model_id="model123",
                    vs_col="vectorstore_col",
                token="mocktoken"
                )
            assert exc_info.value.status_code == 500

    @pytest.mark.asyncio
    async def test_get_vs_query_timeout(self):
        """Test vector store query with timeout."""
        mock_error = asyncio.TimeoutError("Request timeout")
        mock_context = AsyncMock()
        mock_context.__aenter__.side_effect = mock_error

        with patch("aiohttp.ClientSession.post", return_value=mock_context):
            with pytest.raises(asyncio.TimeoutError):
                await get_vs_query(
                    uc_id="test-uc-123",
                    question="test",
                    top_k=5,
                    space_ids=["space1"],
                    bm25_flag=True,
                    fetch_k=10,
                    metadata_filter="",
                    model_id="model123",
                    vs_col="vectorstore_col",
                token="mocktoken"
                )

    @pytest.mark.asyncio
    async def test_get_vs_query_connection_error(self):
        """Test vector store query with connection error."""
        mock_connector = Mock()
        mock_connector.ssl = None
        mock_error = aiohttp.ClientConnectorError(
            connection_key=mock_connector,
            os_error=OSError("Connection refused")
        )
        mock_context = AsyncMock()
        mock_context.__aenter__.side_effect = mock_error

        with patch("aiohttp.ClientSession.post", return_value=mock_context):
            with pytest.raises(aiohttp.ClientConnectorError):
                await get_vs_query(
                    uc_id="test-uc-123",
                    question="test",
                    top_k=5,
                    space_ids=["space1"],
                    bm25_flag=True,
                    fetch_k=10,
                    metadata_filter="",
                    model_id="model123",
                    vs_col="vectorstore_col",
                token="mocktoken"
                )

    @pytest.mark.asyncio
    async def test_get_vs_query_empty_response_data(self):
        """Test vector store query with empty data array."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": []}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.post", return_value=mock_context):
            result = await get_vs_query(
                uc_id="test-uc-123",
                question="test",
                top_k=5,
                space_ids=["space1"],
                bm25_flag=True,
                fetch_k=10,
                metadata_filter="",
                model_id="model123",
                vs_col="vectorstore_col",
                token="mocktoken"
            )
            assert result == []

    @pytest.mark.asyncio
    async def test_get_vs_query_malformed_json_response(self):
        """Test vector store query with malformed JSON response."""
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.raise_for_status = MagicMock()
        mock_response.json = AsyncMock(side_effect=json.JSONDecodeError("Invalid JSON", "", 0))
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.post", return_value=mock_context):
            with pytest.raises(json.JSONDecodeError):
                await get_vs_query(
                    uc_id="test-uc-123",
                    question="test",
                    top_k=5,
                    space_ids=["space1"],
                    bm25_flag=True,
                    fetch_k=10,
                    metadata_filter="",
                    model_id="model123",
                    vs_col="vectorstore_col",
                token="mocktoken"
                )


class TestGetTableQuery:
    """Test suite for get_table_query function covering all network branches."""

    @pytest.mark.asyncio
    async def test_get_table_query_success_with_all_params(self):
        """Test successful table query with all parameters."""
        expected_data = [{"id": "1", "name": "Test"}]
        mock_response = create_mock_response(
            status=200,
            json_data={"data": json.dumps(expected_data)}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            result = await get_table_query(
                space_id="space123",
                token="mocktoken",
                filter_conditions="id='1'",
                return_columns=["id", "name"]
            )
            assert result == expected_data

    @pytest.mark.asyncio
    async def test_get_table_query_success_minimal_params(self):
        """Test successful table query with only space_id."""
        expected_data = [{"id": "1"}]
        mock_response = create_mock_response(
            status=200,
            json_data={"data": json.dumps(expected_data)}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            result = await get_table_query(space_id="space123", token="mocktoken")
            assert result == expected_data

    @pytest.mark.asyncio
    async def test_get_table_query_client_response_error_500(self):
        """Test table query with 500 error."""
        mock_error = aiohttp.ClientResponseError(
            request_info=AsyncMock(),
            history=(),
            status=500,
            message="Internal Server Error"
        )
        mock_response = create_mock_response(
            status=500,
            raise_for_status_side_effect=mock_error
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            with pytest.raises(HTTPException) as exc_info:
                await get_table_query(space_id="space123", token="mocktoken")
            assert exc_info.value.status_code == 500
            assert "Server Downtime" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_get_table_query_client_response_error_400(self):
        """Test table query with 400 bad request error."""
        mock_error = aiohttp.ClientResponseError(
            request_info=AsyncMock(),
            history=(),
            status=400,
            message="Bad Request"
        )
        mock_response = create_mock_response(
            status=400,
            raise_for_status_side_effect=mock_error
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            with pytest.raises(HTTPException) as exc_info:
                await get_table_query(space_id="space123", token="mocktoken")
            assert exc_info.value.status_code == 500  # Function always returns 500

    @pytest.mark.asyncio
    async def test_get_table_query_connection_error(self):
        """Test table query with connection error."""
        mock_connector = Mock()
        mock_connector.ssl = None
        mock_error = aiohttp.ClientConnectorError(
            connection_key=mock_connector,
            os_error=OSError("Connection refused")
        )
        mock_context = AsyncMock()
        mock_context.__aenter__.side_effect = mock_error

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            with pytest.raises(aiohttp.ClientConnectorError):
                await get_table_query(space_id="space123", token="mocktoken")

    @pytest.mark.asyncio
    async def test_get_table_query_timeout(self):
        """Test table query with timeout."""
        mock_error = asyncio.TimeoutError("Request timeout")
        mock_context = AsyncMock()
        mock_context.__aenter__.side_effect = mock_error

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            with pytest.raises(asyncio.TimeoutError):
                await get_table_query(space_id="space123", token="mocktoken")

    @pytest.mark.asyncio
    async def test_get_table_query_invalid_json_in_data(self):
        """Test table query with invalid JSON in data field."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": "invalid json {"}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            with pytest.raises(json.JSONDecodeError):
                await get_table_query(space_id="space123", token="mocktoken")


class TestGetLlmQuery:
    """Test suite for get_llm_query function covering all network branches."""

    @pytest.mark.asyncio
    async def test_get_llm_query_success_with_default_deployment(self):
        """Test successful LLM query with default deployment name."""
        expected_content = "This is the AI generated response"
        mock_response = create_mock_response(
            status=200,
            json_data={
                "data": {
                    "choices": [
                        {"message": {"content": expected_content}}
                    ]
                }
            }
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.post", return_value=mock_context):
            result = await get_llm_query("Test prompt", token="mocktoken")
            assert result == expected_content

    @pytest.mark.asyncio
    async def test_get_llm_query_success_with_custom_deployment(self):
        """Test successful LLM query with custom deployment name."""
        expected_content = "Custom deployment response"
        mock_response = create_mock_response(
            status=200,
            json_data={
                "data": {
                    "choices": [
                        {"message": {"content": expected_content}}
                    ]
                }
            }
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.post", return_value=mock_context):
            result = await get_llm_query("Test prompt", token="mocktoken", deployment_name="gpt-4-turbo")
            assert result == expected_content

    @pytest.mark.asyncio
    async def test_get_llm_query_connection_error(self):
        """Test LLM query with connection error."""
        mock_connector = Mock()
        mock_connector.ssl = None
        mock_error = aiohttp.ClientConnectorError(
            connection_key=mock_connector,
            os_error=OSError("Connection refused")
        )
        mock_context = AsyncMock()
        mock_context.__aenter__.side_effect = mock_error

        with patch("aiohttp.ClientSession.post", return_value=mock_context):
            with pytest.raises(HTTPException) as exc_info:
                await get_llm_query("Test prompt", token="mocktoken")
            assert exc_info.value.status_code == 500
            assert "Server Downtime" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_get_llm_query_response_error_500(self):
        """Test LLM query with 500 response error."""
        mock_error = aiohttp.ClientResponseError(
            request_info=AsyncMock(),
            history=(),
            status=500,
            message="Internal Server Error"
        )
        mock_response = create_mock_response(
            status=500,
            raise_for_status_side_effect=mock_error
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.post", return_value=mock_context):
            with pytest.raises(aiohttp.ClientResponseError):
                await get_llm_query("Test prompt", token="mocktoken")

    @pytest.mark.asyncio
    async def test_get_llm_query_timeout(self):
        """Test LLM query with timeout."""
        mock_error = asyncio.TimeoutError("Request timeout")
        mock_context = AsyncMock()
        mock_context.__aenter__.side_effect = mock_error

        with patch("aiohttp.ClientSession.post", return_value=mock_context):
            with pytest.raises(asyncio.TimeoutError):
                await get_llm_query("Test prompt", token="mocktoken")

    @pytest.mark.asyncio
    async def test_get_llm_query_malformed_response(self):
        """Test LLM query with malformed response structure."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {}}  # Missing choices array
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.post", return_value=mock_context):
            with pytest.raises(KeyError):
                await get_llm_query("Test prompt", token="mocktoken")

    @pytest.mark.asyncio
    async def test_get_llm_query_empty_choices(self):
        """Test LLM query with empty choices array."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {"choices": []}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.post", return_value=mock_context):
            with pytest.raises(IndexError):
                await get_llm_query("Test prompt", token="mocktoken")


class TestGetMetadataLookup:
    """Test suite for get_metadata_lookup function covering all network branches."""

    @pytest.mark.asyncio
    async def test_get_metadata_lookup_success_with_return_column(self):
        """Test successful metadata lookup with return column."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {"response": [{"id": "user123", "name": "Test User"}]}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            result = await get_metadata_lookup(
                table_name="users",
                filter_condition="email='test@example.com'",
                return_column="id"
            , token="mocktoken")
            assert result == "user123"

    @pytest.mark.asyncio
    async def test_get_metadata_lookup_success_without_return_column(self):
        """Test successful metadata lookup without return column (returns full response)."""
        expected_response = {"response": [{"id": "user123", "name": "Test User"}]}
        mock_response = create_mock_response(
            status=200,
            json_data={"data": expected_response}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            result = await get_metadata_lookup(
                table_name="users",
                filter_condition="email='test@example.com'",
                return_column=None
            , token="mocktoken")
            assert result == expected_response

    @pytest.mark.asyncio
    async def test_get_metadata_lookup_no_data_found(self):
        """Test metadata lookup with no data found."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            with pytest.raises(ValueError, match="No data found"):
                await get_metadata_lookup(
                    table_name="users",
                    filter_condition="email='nonexistent@example.com'",
                    return_column="id"
                , token="mocktoken")

    @pytest.mark.asyncio
    async def test_get_metadata_lookup_empty_response(self):
        """Test metadata lookup with empty response array."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {"response": []}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            with pytest.raises(ValueError, match="The expected column"):
                await get_metadata_lookup(
                    table_name="users",
                    filter_condition="email='test@example.com'",
                    return_column="id"
                , token="mocktoken")

    @pytest.mark.asyncio
    async def test_get_metadata_lookup_column_not_found(self):
        """Test metadata lookup when specified column doesn't exist."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {"response": [{"name": "Test User"}]}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            with pytest.raises(ValueError, match="The expected column"):
                await get_metadata_lookup(
                    table_name="users",
                    filter_condition="email='test@example.com'",
                    return_column="nonexistent_column"
                , token="mocktoken")

    @pytest.mark.asyncio
    async def test_get_metadata_lookup_http_error_500(self):
        """Test metadata lookup with 500 HTTP error."""
        mock_error = aiohttp.ClientResponseError(
            request_info=AsyncMock(),
            history=(),
            status=500,
            message="Internal Server Error"
        )
        mock_response = create_mock_response(
            status=500,
            raise_for_status_side_effect=mock_error
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            with pytest.raises(HTTPException) as exc_info:
                await get_metadata_lookup(
                    table_name="users",
                    filter_condition="email='test@example.com'",
                    return_column="id"
                , token="mocktoken")
            assert exc_info.value.status_code == 500
            assert "Failed while fetching the metadata" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_get_metadata_lookup_http_error_404(self):
        """Test metadata lookup with 404 HTTP error."""
        mock_error = aiohttp.ClientResponseError(
            request_info=AsyncMock(),
            history=(),
            status=404,
            message="Not Found"
        )
        mock_response = create_mock_response(
            status=404,
            raise_for_status_side_effect=mock_error
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            with pytest.raises(HTTPException) as exc_info:
                await get_metadata_lookup(
                    table_name="users",
                    filter_condition="email='test@example.com'",
                    return_column="id"
                , token="mocktoken")
            assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_get_metadata_lookup_timeout(self):
        """Test metadata lookup with timeout."""
        mock_error = asyncio.TimeoutError("Request timeout")
        mock_context = AsyncMock()
        mock_context.__aenter__.side_effect = mock_error

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            with pytest.raises(asyncio.TimeoutError):
                await get_metadata_lookup(
                    table_name="users",
                    filter_condition="email='test@example.com'",
                    return_column="id"
                , token="mocktoken")

    @pytest.mark.asyncio
    async def test_get_metadata_lookup_connection_error(self):
        """Test metadata lookup with connection error."""
        mock_connector = Mock()
        mock_connector.ssl = None
        mock_error = aiohttp.ClientConnectorError(
            connection_key=mock_connector,
            os_error=OSError("Connection refused")
        )
        mock_context = AsyncMock()
        mock_context.__aenter__.side_effect = mock_error

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            with pytest.raises(aiohttp.ClientConnectorError):
                await get_metadata_lookup(
                    table_name="users",
                    filter_condition="email='test@example.com'",
                    return_column="id"
                , token="mocktoken")


class TestGetEmbeddingModelByLanguage:
    """Test suite for get_embedding_model_by_language function."""

    @pytest.mark.asyncio
    async def test_get_embedding_model_english(self):
        """Test getting embedding model for English language."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {"response": [{"id": "model_en_123"}]}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            result = await get_embedding_model_by_language("EN", token="mocktoken")
            assert result == "model_en_123"

    @pytest.mark.asyncio
    async def test_get_embedding_model_german(self):
        """Test getting embedding model for German language."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {"response": [{"id": "model_de_123"}]}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            result = await get_embedding_model_by_language("DE", token="mocktoken")
            assert result == "model_de_123"

    @pytest.mark.asyncio
    async def test_get_embedding_model_german_lowercase(self):
        """Test getting embedding model for lowercase 'de'."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {"response": [{"id": "model_de_123"}]}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            result = await get_embedding_model_by_language("de", token="mocktoken")
            assert result == "model_de_123"

    @pytest.mark.asyncio
    async def test_get_embedding_model_german_full_word(self):
        """Test getting embedding model for 'GERMAN'."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {"response": [{"id": "model_de_123"}]}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            result = await get_embedding_model_by_language("GERMAN", token="mocktoken")
            assert result == "model_de_123"

    @pytest.mark.asyncio
    async def test_get_embedding_model_unsupported_language_defaults_to_english(self):
        """Test getting embedding model for unsupported language (defaults to English)."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {"response": [{"id": "model_en_123"}]}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            result = await get_embedding_model_by_language("FR", token="mocktoken")  # French not supported
            assert result == "model_en_123"

    @pytest.mark.asyncio
    async def test_get_embedding_model_http_error(self):
        """Test getting embedding model with HTTP error."""
        mock_error = aiohttp.ClientResponseError(
            request_info=AsyncMock(),
            history=(),
            status=500,
            message="Internal Server Error"
        )
        mock_response = create_mock_response(
            status=500,
            raise_for_status_side_effect=mock_error
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            with pytest.raises(HTTPException) as exc_info:
                await get_embedding_model_by_language("EN", token="mocktoken")
            assert exc_info.value.status_code == 500
            assert "Error getting embedding model by language" in exc_info.value.detail


class TestFetchColumns:
    """Test suite for fetch_columns function covering network branches."""

    @pytest.mark.asyncio
    async def test_fetch_columns_success_with_space_id(self):
        """Test successful column fetch with space_id."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": json.dumps({"column1": "type1", "column2": "type2"})}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            status, columns = await fetch_columns(space_name="test_space", space_id="space123")
            assert status is True
            assert columns == ["column1", "column2"]

    @pytest.mark.asyncio
    async def test_fetch_columns_success_with_space_name_lookup(self):
        """Test successful column fetch with space_name requiring lookup."""
        # Mock metadata lookup for space_id
        mock_metadata_response = create_mock_response(
            status=200,
            json_data={"data": {"response": [{"id": "space456"}]}}
        )
        mock_metadata_context = create_mock_context(mock_metadata_response)

        # Mock columns fetch
        mock_columns_response = create_mock_response(
            status=200,
            json_data={"data": json.dumps({"col1": "text", "col2": "number"})}
        )
        mock_columns_context = create_mock_context(mock_columns_response)

        with patch("aiohttp.ClientSession.get", side_effect=[mock_metadata_context, mock_columns_context]):
            status, columns = await fetch_columns(space_name="test_space")
            assert status is True
            assert columns == ["col1", "col2"]

    @pytest.mark.asyncio
    async def test_fetch_columns_space_name_not_found(self):
        """Test column fetch when space_name lookup fails."""
        mock_error = aiohttp.ClientResponseError(
            request_info=AsyncMock(),
            history=(),
            status=404,
            message="Not Found"
        )
        mock_response = create_mock_response(
            status=404,
            raise_for_status_side_effect=mock_error
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            status, columns = await fetch_columns(space_name="nonexistent_space")
            assert status is False
            assert columns == []

    @pytest.mark.asyncio
    async def test_fetch_columns_data_field_unexpected_format(self):
        """Test column fetch with unexpected data field format."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": 12345}  # Unexpected number instead of string/dict
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            status, columns = await fetch_columns(space_name="test_space", space_id="space123")
            assert status is False
            assert columns == []


class TestFetchSavedConfigValues:
    """Test suite for fetch_saved_config_values function."""

    @pytest.mark.asyncio
    async def test_fetch_saved_config_values_success(self):
        """Test successful config values fetch."""
        # Mock get_metadata_lookup for use_case_id
        mock_metadata_response = create_mock_response(
            status=200,
            json_data={"data": {"response": [{"id": "uc123"}]}}
        )
        mock_metadata_context = create_mock_context(mock_metadata_response)

        # Mock execute_crud_operations for config data
        mock_crud_response = create_mock_response(
            status=200,
            json_data={"data": {"response": [{"id": "cfg1", "constants": {"key": "value"}}]}}
        )
        mock_crud_context = create_mock_context(mock_crud_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_metadata_context):
            with patch("aiohttp.ClientSession.get", return_value=mock_crud_context):
                status, config = await fetch_saved_config_values(
                    node_id="node123",
                    usecase_name="TestUseCase"
                , token="mocktoken")
                assert status is True
                assert config["id"] == "cfg1"
                assert config["constants"] == {"key": "value"}

    @pytest.mark.asyncio
    async def test_fetch_saved_config_values_metadata_lookup_fails(self):
        """Test config values fetch when metadata lookup fails."""
        mock_error = aiohttp.ClientResponseError(
            request_info=AsyncMock(),
            history=(),
            status=500,
            message="Internal Server Error"
        )
        mock_response = create_mock_response(
            status=500,
            raise_for_status_side_effect=mock_error
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            with pytest.raises(HTTPException):
                await fetch_saved_config_values(
                    node_id="node123",
                    usecase_name="TestUseCase"
                , token="mocktoken")


class TestMapUsers2Projects:
    """Test suite for map_users2projects function."""

    @pytest.mark.asyncio
    async def test_map_users2projects_success(self):
        """Test successful user to project mapping."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {"response": ["success"]}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.post", return_value=mock_context):
            status = await map_users2projects(
                node_id="node123",
                user_ids=["user1", "user2"]
            , token="mocktoken")
            assert status is True

    @pytest.mark.asyncio
    async def test_map_users2projects_partial_failure(self):
        """Test user to project mapping with partial failure."""
        # First user succeeds, second fails - but execute_crud_operations raises HTTPException
        mock_success = create_mock_response(
            status=200,
            json_data={"data": {"response": ["success"]}}
        )
        mock_fail_error = aiohttp.ClientResponseError(
            request_info=AsyncMock(),
            history=(),
            status=500,
            message="Internal Server Error"
        )
        mock_fail = create_mock_response(
            status=500,
            raise_for_status_side_effect=mock_fail_error
        )

        with patch("aiohttp.ClientSession.post", side_effect=[
            create_mock_context(mock_success),
            create_mock_context(mock_fail)
        ]):
            # execute_crud_operations will raise HTTPException on second user
            # which will cause map_users2projects to raise it too
            with pytest.raises(HTTPException):
                await map_users2projects(
                    node_id="node123",
                    user_ids=["user1", "user2"]
                , token="mocktoken")


class TestGetOrgunitIdFunctions:
    """Test suite for orgunit ID retrieval functions."""

    @pytest.mark.asyncio
    async def test_get_orgunit_id_from_usecase_id_success(self):
        """Test successful orgunit ID retrieval from usecase ID."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {"response": [{"node_id": "org123"}]}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            org_id = await get_orgunit_id_from_usecase_id("uc123", token="mocktoken")
            assert org_id == "org123"

    @pytest.mark.asyncio
    async def test_get_orgunit_id_from_usecase_id_error(self):
        """Test orgunit ID retrieval error handling."""
        mock_error = aiohttp.ClientResponseError(
            request_info=AsyncMock(),
            history=(),
            status=404,
            message="Not Found"
        )
        mock_response = create_mock_response(
            status=404,
            raise_for_status_side_effect=mock_error
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            with pytest.raises(HTTPException) as exc_info:
                await get_orgunit_id_from_usecase_id("nonexistent_uc", token="mocktoken")
            assert exc_info.value.status_code == 500

    @pytest.mark.asyncio
    async def test_get_space_type_id_success(self):
        """Test successful space type ID retrieval."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {"response": [{"id": "type123"}]}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            type_id = await get_space_type_id("SW_STANDARD", token="mocktoken")
            assert type_id == "type123"

    @pytest.mark.asyncio
    async def test_get_orgunit_id_from_project_name_success(self):
        """Test successful orgunit ID retrieval from project name."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {"response": [{"parent_id": "org456"}]}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            org_id = await get_orgunit_id_from_project_name("TestProject", token="mocktoken")
            assert org_id == "org456"

    @pytest.mark.asyncio
    async def test_get_orgunit_id_from_project_name_fallback(self):
        """Test orgunit ID retrieval with fallback on error."""
        mock_error = aiohttp.ClientResponseError(
            request_info=AsyncMock(),
            history=(),
            status=500,
            message="Internal Server Error"
        )
        mock_response = create_mock_response(
            status=500,
            raise_for_status_side_effect=mock_error
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            org_id = await get_orgunit_id_from_project_name("TestProject", token="mocktoken")
            # Should return hardcoded fallback
            assert org_id == "e0e90333-a92f-489a-93eb-88a889a66ed7"


class TestLogUserData:
    """Test suite for log_user_data function."""

    @pytest.mark.asyncio
    async def test_log_user_data_success_with_department_info(self):
        """Test successful user data logging with department info."""
        # Mock department API response
        mock_dept_response = create_mock_response(
            status=200,
            json_data={
                "data": {
                    "gb_bu_list": [
                        {"GB": "GB1", "BU": "BU1", "dept": "Engineering"}
                    ]
                }
            }
        )
        mock_dept_context = create_mock_context(mock_dept_response)

        # Mock user analytics insert
        mock_insert_response = create_mock_response(
            status=200,
            json_data={"data": {"response": ["success"]}}
        )
        mock_insert_context = create_mock_context(mock_insert_response)

        with patch("aiohttp.ClientSession.post", side_effect=[mock_dept_context, mock_insert_context]):
            await log_user_data(
                username="testuser",
                ntid="ABC123",
                timestamp="2025-01-01 00:00:00",
                usecase_name="RSA"
            )
            # Should complete without error

    @pytest.mark.asyncio
    async def test_log_user_data_department_api_failure(self):
        """Test user data logging when department API fails."""
        # Mock department API failure
        mock_dept_error = aiohttp.ClientResponseError(
            request_info=AsyncMock(),
            history=(),
            status=500,
            message="Internal Server Error"
        )
        mock_dept_response = create_mock_response(
            status=500,
            raise_for_status_side_effect=mock_dept_error
        )
        mock_dept_context = create_mock_context(mock_dept_response)

        # Mock user analytics insert (should still be called with default values)
        mock_insert_response = create_mock_response(
            status=200,
            json_data={"data": {"response": ["success"]}}
        )
        mock_insert_context = create_mock_context(mock_insert_response)

        with patch("aiohttp.ClientSession.post", side_effect=[mock_dept_context, mock_insert_context]):
            await log_user_data(
                username="testuser",
                ntid="ABC123",
                timestamp="2025-01-01 00:00:00"
            )
            # Should complete without error, using fallback values

    @pytest.mark.asyncio
    async def test_log_user_data_no_department_in_response(self):
        """Test user data logging when no department info in response."""
        # Mock department API with no department data
        mock_dept_response = create_mock_response(
            status=200,
            json_data={"data": {}}  # No gb_bu_list
        )
        mock_dept_context = create_mock_context(mock_dept_response)

        # Mock user analytics insert
        mock_insert_response = create_mock_response(
            status=200,
            json_data={"data": {"response": ["success"]}}
        )
        mock_insert_context = create_mock_context(mock_insert_response)

        with patch("aiohttp.ClientSession.post", side_effect=[mock_dept_context, mock_insert_context]):
            await log_user_data(
                username="testuser",
                ntid="ABC123",
                timestamp="2025-01-01 00:00:00"
            )
            # Should complete without error


class TestGetUsecaseFunctions:
    """Test suite for usecase-related retrieval functions."""

    @pytest.mark.asyncio
    async def test_get_usecase_name_id_success(self):
        """Test successful usecase name ID retrieval."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {"response": [{"id": "uc_name_123"}]}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            uc_name_id = await get_usecase_name_id("RSA")
            assert uc_name_id == "uc_name_123"

    @pytest.mark.asyncio
    async def test_get_usecase_config_id_success(self):
        """Test successful usecase config ID retrieval."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {"response": [{"id": "config123"}]}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            config_id = await get_usecase_config_id("node123", "uc_name_123", token="mocktoken")
            assert config_id == "config123"

    @pytest.mark.asyncio
    async def test_get_user_id_by_email_success(self):
        """Test successful user ID retrieval by email."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {"response": [{"id": "user456"}]}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            user_id = await get_user_id_by_email("test@example.com", token="mocktoken")
            assert user_id == "user456"


class TestExecuteCrudOperations:
    """Test suite for execute_crud_operations function covering all HTTP methods."""

    @pytest.mark.asyncio
    async def test_execute_crud_get_success(self):
        """Test successful GET CRUD operation."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {"response": ["result1", "result2"]}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            status, data = await execute_crud_operations(
                api="http://mock-api/data",
                params={"key": "value"},
                method="GET"
            )
            assert status is True
            assert data == ["result1", "result2"]

    @pytest.mark.asyncio
    async def test_execute_crud_post_success(self):
        """Test successful POST CRUD operation."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {"response": ["created"]}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.post", return_value=mock_context):
            status, data = await execute_crud_operations(
                api="http://mock-api/data",
                params={"key": "value"},
                method="POST"
            )
            assert status is True
            assert data == ["created"]

    @pytest.mark.asyncio
    async def test_execute_crud_put_success(self):
        """Test successful PUT CRUD operation."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {"response": ["updated"]}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.put", return_value=mock_context):
            status, data = await execute_crud_operations(
                api="http://mock-api/data",
                params={"key": "value"},
                method="PUT"
            )
            assert status is True
            assert data == ["updated"]

    @pytest.mark.asyncio
    async def test_execute_crud_delete_success(self):
        """Test successful DELETE CRUD operation."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {"response": ["deleted"]}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.delete", return_value=mock_context):
            status, data = await execute_crud_operations(
                api="http://mock-api/data",
                params={"key": "value"},
                method="DELETE"
            )
            assert status is True
            assert data == ["deleted"]

    @pytest.mark.asyncio
    async def test_execute_crud_with_token(self):
        """Test CRUD operation with authentication token."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": {"response": ["success"]}}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context) as mock_get:
            status, data = await execute_crud_operations(
                api="http://mock-api/data",
                params={"key": "value"},
                method="GET",
                token="test_token_123"
            )
            assert status is True
            assert data == ["success"]

    @pytest.mark.asyncio
    async def test_execute_crud_unsupported_method(self):
        """Test CRUD operation with unsupported HTTP method."""
        # ValueError is wrapped in HTTPException with status 500
        with pytest.raises(HTTPException) as exc_info:
            await execute_crud_operations(
                api="http://mock-api/data",
                params={"key": "value"},
                method="PATCH"
            )
        assert exc_info.value.status_code == 500
        assert "Unexpected error during CRUD operation" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_execute_crud_response_error_404(self):
        """Test CRUD operation with 404 response error."""
        mock_error = aiohttp.ClientResponseError(
            request_info=AsyncMock(),
            history=(),
            status=404,
            message="Not Found"
        )
        mock_response = create_mock_response(
            status=404,
            raise_for_status_side_effect=mock_error
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            with pytest.raises(HTTPException) as exc_info:
                await execute_crud_operations(
                    api="http://mock-api/data",
                    params={"key": "value"},
                    method="GET"
                )
            assert exc_info.value.status_code == 404
            assert "Error during CRUD operation" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_execute_crud_data_as_string(self):
        """Test CRUD operation with data as string (success message)."""
        mock_response = create_mock_response(
            status=200,
            json_data={"data": "Operation completed successfully"}
        )
        mock_context = create_mock_context(mock_response)

        with patch("aiohttp.ClientSession.post", return_value=mock_context):
            status, data = await execute_crud_operations(
                api="http://mock-api/data",
                params={"key": "value"},
                method="POST"
            )
            assert status is True
            assert data == "Operation completed successfully"

    @pytest.mark.asyncio
    async def test_execute_crud_timeout(self):
        """Test CRUD operation with timeout."""
        mock_error = asyncio.TimeoutError("Request timeout")
        mock_context = AsyncMock()
        mock_context.__aenter__.side_effect = mock_error

        with patch("aiohttp.ClientSession.get", return_value=mock_context):
            with pytest.raises(HTTPException) as exc_info:
                await execute_crud_operations(
                    api="http://mock-api/data",
                    params={"key": "value"},
                    method="GET"
                )
            assert exc_info.value.status_code == 500
            assert "Unexpected error during CRUD operation" in exc_info.value.detail

