import pytest
from fastapi import HTTPException, UploadFile
from unittest.mock import AsyncMock, MagicMock
from io import BytesIO
from _paths import parent_path

from api.v1.user_flow.user_flow_handler import (
    handle_get_requirements_columns,
    handle_get_final_similarity,
    handle_current_requirements_upload,
    handle_get_requirements_file,
    handle_download_similar_requirements_file,
    handle_trigger_pipeline,
    handle_get_pipeline_progress,
)
from services.user_flow.user_flow_services import (
    attribute_values_mapping,
)

parent_path = parent_path


@pytest.mark.asyncio
class TestUserFlowHandlerUncoveredLines:
    """Test suite for User Flow handler functions covering previously uncovered lines."""

    async def test_handle_get_requirements_columns_excel_file(self, mocker):
        """Test handle_get_requirements_columns with Excel file."""
        # Mock Excel file
        mock_file = MagicMock(spec=UploadFile)
        mock_file.content_type = (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        mock_file.file = BytesIO(b"excel content")

        # Mock pandas operations
        mock_df = MagicMock()
        mock_df.columns.tolist.return_value = ["ID", "Description", "Module"]
        mock_df.__len__.return_value = 100
        mocker.patch("pandas.read_excel", return_value=mock_df)

        result = await handle_get_requirements_columns(mock_file)

        # Assertions for lines 375-382
        assert result["columns"] == ["ID", "Description", "Module"]
        assert result["file_type"] == "excel"
        assert result["row_count"] == 100
        assert result["mapping_required_for"] == [
            "ID",
            "Description",
            "Additional Description",
        ]

    async def test_handle_get_requirements_columns_json_list(self, mocker):
        """Test handle_get_requirements_columns with JSON list format."""
        # Mock JSON file
        mock_file = MagicMock(spec=UploadFile)
        mock_file.content_type = "application/json"
        mock_file.read = AsyncMock(return_value=b'[{"id": "1", "text": "requirement"}]')

        result = await handle_get_requirements_columns(mock_file)

        # Assertions for lines 384-393
        assert result["columns"] == ["id", "text"]
        assert result["file_type"] == "json"
        assert result["row_count"] == 1

    async def test_handle_get_requirements_columns_json_dict_objects(self, mocker):
        """Test handle_get_requirements_columns with JSON dict containing objects."""
        # Mock JSON file with dict of requirement objects
        mock_file = MagicMock(spec=UploadFile)
        mock_file.content_type = "application/json"
        mock_file.read = AsyncMock(
            return_value=b'{"req1": {"id": "1", "text": "req text"}}'
        )

        result = await handle_get_requirements_columns(mock_file)

        # Assertions for lines 394-403
        assert result["columns"] == ["id", "text"]
        assert result["file_type"] == "json"
        assert result["row_count"] == 1

    async def test_handle_get_requirements_columns_json_dict_strings(self, mocker):
        """Test handle_get_requirements_columns with JSON dict containing strings."""
        # Mock JSON file with dict of string values
        mock_file = MagicMock(spec=UploadFile)
        mock_file.content_type = "application/json"
        mock_file.read = AsyncMock(
            return_value=b'{"req1": "requirement text", "req2": "another req"}'
        )

        result = await handle_get_requirements_columns(mock_file)

        # Assertions for lines 404-409
        assert result["columns"] == ["ID", "Description"]
        assert result["file_type"] == "json"
        assert result["row_count"] == 2

    async def test_handle_get_requirements_columns_file_processing_error(self, mocker):
        """Test handle_get_requirements_columns with file processing error."""
        # Mock file that causes processing error
        mock_file = MagicMock(spec=UploadFile)
        mock_file.content_type = "application/json"
        mock_file.read = AsyncMock(side_effect=Exception("File read error"))

        # Should raise HTTPException for lines 411-413
        with pytest.raises(HTTPException) as exc_info:
            await handle_get_requirements_columns(mock_file)

        assert exc_info.value.status_code == 500
        assert "Error processing file" in str(exc_info.value.detail)

    async def test_handle_get_final_similarity_keyerror(self, mocker):
        """Test handle_get_final_similarity with KeyError in metadata lookup."""
        # Mock get_metadata_lookup to raise KeyError
        mock_get_metadata = AsyncMock(side_effect=KeyError("missing key"))
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.get_metadata_lookup", mock_get_metadata
        )

        # Should raise KeyError for lines 475-477
        with pytest.raises(KeyError) as exc_info:
            await handle_get_final_similarity(
                requirement_id="req1",
                requirement="test requirement",
                uc_id="uc123",
                modules=["module1"],
                threshold=0.8,
                top_k=5,
                attributes=[{"attr": "value"}],
                attribute_values=None,
                base_projects=["project1"],
                token="mocktoken",
            )

        assert "The required key for metadata lookup is missing" in str(exc_info.value)

    async def test_handle_get_final_similarity_valueerror(self, mocker):
        """Test handle_get_final_similarity with ValueError in metadata lookup."""
        # Mock get_metadata_lookup to raise ValueError
        mock_get_metadata = AsyncMock(side_effect=ValueError("invalid value"))
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.get_metadata_lookup", mock_get_metadata
        )

        # Should raise ValueError for lines 478-480
        with pytest.raises(ValueError) as exc_info:
            await handle_get_final_similarity(
                requirement_id="req1",
                requirement="test requirement",
                uc_id="uc123",
                modules=["module1"],
                threshold=0.8,
                top_k=5,
                attributes=[{"attr": "value"}],
                attribute_values=None,
                base_projects=["project1"],
                token="mocktoken",
            )

        assert "Invalid value provided for metadata lookup" in str(exc_info.value)

    async def test_handle_get_final_similarity_convert_project_attributeerror(
        self, mocker
    ):
        """Test handle_get_final_similarity with AttributeError in convert_project_name_to_space_id."""
        # Mock successful metadata lookup
        mock_get_metadata = AsyncMock(return_value={"req_module": "module_col"})
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.get_metadata_lookup", mock_get_metadata
        )

        # Test AttributeError case (lines 493-498)
        mock_convert = AsyncMock(side_effect=AttributeError("invalid attribute"))
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.convert_project_name_to_space_id",
            mock_convert,
        )

        with pytest.raises(AttributeError) as exc_info:
            await handle_get_final_similarity(
                requirement_id="req1",
                requirement="test requirement",
                uc_id="uc123",
                modules=["module1"],
                threshold=0.8,
                top_k=5,
                attributes=[{"attr": "value"}],
                attribute_values=None,
                base_projects=["invalid_project"],
                token="mocktoken",
            )

        assert "Invalid attribute encountered while processing base project" in str(
            exc_info.value
        )

    async def test_handle_get_final_similarity_convert_project_valueerror(self, mocker):
        """Test handle_get_final_similarity with ValueError in convert_project_name_to_space_id."""
        # Mock successful metadata lookup
        mock_get_metadata = AsyncMock(return_value={"req_module": "module_col"})
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.get_metadata_lookup", mock_get_metadata
        )

        # Test ValueError case (lines 499-504)
        mock_convert = AsyncMock(side_effect=ValueError("invalid value"))
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.convert_project_name_to_space_id",
            mock_convert,
        )

        with pytest.raises(ValueError) as exc_info:
            await handle_get_final_similarity(
                requirement_id="req1",
                requirement="test requirement",
                uc_id="uc123",
                modules=["module1"],
                threshold=0.8,
                top_k=5,
                attributes=[{"attr": "value"}],
                attribute_values=None,
                base_projects=["invalid_project"],
                token="mocktoken",
            )

        assert "Invalid base project name: invalid_project" in str(exc_info.value)

    async def test_handle_get_final_similarity_convert_project_http_exception(
        self, mocker
    ):
        """Test handle_get_final_similarity with HTTPException in convert_project_name_to_space_id."""
        # Mock successful metadata lookup
        mock_get_metadata = AsyncMock(return_value={"req_module": "module_col"})
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.get_metadata_lookup", mock_get_metadata
        )

        # Test HTTPException case (lines 505-512)
        mock_convert = AsyncMock(
            side_effect=HTTPException(status_code=404, detail="Not found")
        )
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.convert_project_name_to_space_id",
            mock_convert,
        )

        with pytest.raises(HTTPException) as exc_info:
            await handle_get_final_similarity(
                requirement_id="req1",
                requirement="test requirement",
                uc_id="uc123",
                modules=["module1"],
                threshold=0.8,
                top_k=5,
                attributes=[{"attr": "value"}],
                attribute_values=None,
                base_projects=["invalid_project"],
                token="mocktoken",
            )

        assert exc_info.value.status_code == 400
        assert "Invalid base project name: invalid_project" in str(
            exc_info.value.detail
        )

    # async def test_handle_get_final_similarity_fewshots_indexerror(self, mocker):
    #     """Test handle_get_final_similarity with IndexError in get_fewshots."""
    #     # Mock successful metadata lookup and convert
    #     mock_get_metadata = AsyncMock(
    #         return_value={
    #             "req_module": "module_col",
    #             "req_id": "id",
    #             "req_column": "text",
    #         }
    #     )
    #     mocker.patch(
    #         "api.v1.user_flow.user_flow_handler.get_metadata_lookup", mock_get_metadata
    #     )

    #     mock_convert = AsyncMock(return_value="space123")
    #     mocker.patch(
    #         "api.v1.user_flow.user_flow_handler.convert_project_name_to_space_id",
    #         mock_convert,
    #     )

    #     # Test IndexError case (lines 524-528)
    #     mock_get_fewshots = AsyncMock(side_effect=IndexError("index error"))
    #     mocker.patch(
    #         "api.v1.user_flow.user_flow_handler.get_fewshots", mock_get_fewshots
    #     )

    #     with pytest.raises(IndexError) as exc_info:
    #         await handle_get_final_similarity(
    #             requirement_id="req1",
    #             requirement="test requirement",
    #             uc_id="uc123",
    #             modules=["module1"],
    #             threshold=0.8,
    #             top_k=5,
    #             attributes=[{"attr": "value"}],
    #             attribute_values=None,
    #             base_projects=["project1"],
    #         )

    #     assert "Invalid index access while fetching few-shot examples" in str(
    #         exc_info.value
    #     )

    # async def test_handle_get_final_similarity_empty_context_list(self, mocker):
    #     """Test handle_get_final_similarity with empty context list."""
    #     # Mock successful operations but empty context list
    #     mock_get_metadata = AsyncMock(
    #         return_value={
    #             "req_module": "module_col",
    #             "req_id": "id",
    #             "req_column": "text",
    #         }
    #     )
    #     mocker.patch(
    #         "api.v1.user_flow.user_flow_handler.get_metadata_lookup", mock_get_metadata
    #     )

    #     mock_convert = AsyncMock(return_value="space123")
    #     mocker.patch(
    #         "api.v1.user_flow.user_flow_handler.convert_project_name_to_space_id",
    #         mock_convert,
    #     )

    #     # Mock get_fewshots to return empty context list (lines 533-534)
    #     mock_get_fewshots = AsyncMock(return_value={"context_list": []})
    #     mocker.patch(
    #         "api.v1.user_flow.user_flow_handler.get_fewshots", mock_get_fewshots
    #     )

    #     with pytest.raises(ValueError) as exc_info:
    #         await handle_get_final_similarity(
    #             requirement_id="req1",
    #             requirement="test requirement",
    #             uc_id="uc123",
    #             modules=["module1"],
    #             threshold=0.8,
    #             top_k=5,
    #             attributes=[{"attr": "value"}],
    #             attribute_values=None,
    #             base_projects=["project1"],
    #         )

    #     assert "context_list is empty or not found in vector_store_result" in str(
    #         exc_info.value
    #     )

    async def test_handle_get_final_similarity_context_processing_keyerror(
        self, mocker
    ):
        """Test handle_get_final_similarity with KeyError during context item processing."""
        # Mock successful setup with all required keys
        mock_get_metadata = AsyncMock(
            return_value={
                "req_module": "module_col",
                "req_id": "id_col",
                "req_column": "text_col",
            }
        )
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.get_metadata_lookup", mock_get_metadata
        )

        mock_convert = AsyncMock(return_value="space123")
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.convert_project_name_to_space_id",
            mock_convert,
        )

        # Mock context with missing keys to trigger KeyError (lines 544-546)
        mock_get_fewshots = AsyncMock(
            return_value={
                "context_list": [{"missing_row_id": "123"}]  # Missing TABLE_ROW_ID
            }
        )
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.get_fewshots", mock_get_fewshots
        )

        # Mock environment variables for context processing
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.env.CONTEXT_LIST", "context_list"
        )
        mocker.patch("api.v1.user_flow.user_flow_handler.env.TABLE_ROW_ID", "row_id")
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.env.VS_COSINE_SCORE", "cosine_score"
        )
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.env.CONSTANTS_REQ_ID_COLUMN", "req_id"
        )
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.env.CONSTANTS_MODULE_COLUMN",
            "req_module",
        )
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.env.CONSTANTS_REQ_COLUMN", "req_column"
        )

        with pytest.raises(KeyError) as exc_info:
            await handle_get_final_similarity(
                requirement_id="req1",
                requirement="test requirement",
                uc_id="uc123",
                modules=["module1"],
                threshold=0.8,
                top_k=5,
                attributes=[{"attr": "value"}],
                attribute_values=None,
                base_projects=["project1"],
                token="mocktoken",
            )

        assert "Missing key in context item 0" in str(exc_info.value)

    async def test_attribute_values_mapping_function(self, mocker):
        """Test _attribute_values_mapping function."""
        # Test lines 668-687
        similar_requirement_output = {
            "attribute1": "old_value",
            "attribute2": "keep_value",
        }

        attribute_values = [
            {
                "attribute": "attribute1",
                "values": [{"originalValue": "old_value", "newValue": "new_value"}],
            },
            {
                "attribute": "nonexistent_attr",
                "values": [{"originalValue": "any", "newValue": "other"}],
            },
        ]

        result = attribute_values_mapping(similar_requirement_output, attribute_values)

        # Lines 670-672: Check if attribute exists
        # Lines 673-684: Process value mapping
        assert result["attribute1"] == "new_value"  # Value should be replaced
        assert result["attribute2"] == "keep_value"  # Value should remain unchanged

    @pytest.mark.asyncio
    async def test_handle_current_requirements_upload_successful(self, mocker):
        """Test handle_current_requirements_upload with successful JSON upload."""

        # Mock UCID validation to pass (mock where it's used, not where it's defined)
        mock_check_valid_ucid = AsyncMock(return_value=True)
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.check_valid_ucid", mock_check_valid_ucid
        )

        # Mock file object
        mock_file = MagicMock()
        mock_file.content_type = "application/json"
        mock_file.read = AsyncMock(
            return_value=b'[{"REQ_ID": "1", "REQ_TEXT": "requirement"}]'
        )

        # Patch save_to_blob_storage (instead of upload_doors_requirements_file)
        mock_save = AsyncMock(return_value=None)
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.save_to_blob_storage",
            mock_save,
        )

        # Patch env values to satisfy required columns
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.env.REQ_ID_COLUMN_CURRENT", "REQ_ID"
        )
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.env.REQ_COLUMN_CURRENT", "REQ_TEXT"
        )

        result = await handle_current_requirements_upload(
            upload_file=mock_file,
            usecase_config_id="uc123",
            user_email="testuser@example.com",
            current_user="testuser",
            token="mocktoken",
        )

        # Assertions
        assert result["status"].startswith("Requirements file processed")
        assert result["uc_id"] == "uc123"
        assert result["username"] == "testuser"
        assert "timestamp" in result

        mock_save.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_handle_current_requirements_upload_invalid_json(self, mocker):
        """Test upload fails when invalid JSON is provided."""

        # Mock UCID validation to pass (mock where it's used, not where it's defined)
        mock_check_valid_ucid = AsyncMock(return_value=True)
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.check_valid_ucid", mock_check_valid_ucid
        )

        mock_file = MagicMock()
        mock_file.content_type = "application/json"
        mock_file.read = AsyncMock(return_value=b"invalid-json")

        with pytest.raises(HTTPException) as exc_info:
            await handle_current_requirements_upload(
                upload_file=mock_file,
                usecase_config_id="uc123",
                user_email="test@example.com",
                current_user="tester",
                token="mocktoken",
            )

        assert exc_info.value.status_code == 500
        assert "Invalid JSON format" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_handle_current_requirements_upload_missing_required_columns(
        self, mocker
    ):
        """Test upload succeeds even when JSON does not contain required columns (validation happens at retrieval time)."""

        # Mock UCID validation to pass (mock where it's used, not where it's defined)
        mock_check_valid_ucid = AsyncMock(return_value=True)
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.check_valid_ucid", mock_check_valid_ucid
        )

        mock_file = MagicMock()
        mock_file.content_type = "application/json"
        mock_file.read = AsyncMock(return_value=b'[{"wrong": "1"}]')

        # Patch env values to enforce required keys
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.env.REQ_ID_COLUMN_CURRENT", new="REQ_ID"
        )
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.env.REQ_COLUMN_CURRENT", new="REQ_TEXT"
        )

        # Mock blob storage save to succeed
        mock_save_blob = AsyncMock(return_value=None)
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.save_to_blob_storage",
            mock_save_blob,
        )

        # Should succeed - validation happens during retrieval, not upload
        result = await handle_current_requirements_upload(
            upload_file=mock_file,
            usecase_config_id="uc123",
            user_email="test@example.com",
            current_user="tester",
            token="mocktoken",
        )

        # Verify upload succeeded
        assert (
            result["status"] == "Requirements file processed and saved to blob storage"
        )
        assert result["uc_id"] == "uc123"
        assert "username" in result
        assert "timestamp" in result

        # Verify blob storage was called
        mock_save_blob.assert_called_once()

    @pytest.mark.asyncio
    async def test_handle_current_requirements_upload_unsupported_file_type(
        self, mocker
    ):
        """Test upload fails when file type is not JSON."""

        # Mock UCID validation to pass (mock where it's used, not where it's defined)
        mock_check_valid_ucid = AsyncMock(return_value=True)
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.check_valid_ucid", mock_check_valid_ucid
        )

        mock_file = MagicMock()
        mock_file.content_type = "text/plain"
        mock_file.read = AsyncMock(return_value=b"not-json")

        with pytest.raises(HTTPException) as exc_info:
            await handle_current_requirements_upload(
                upload_file=mock_file,
                usecase_config_id="uc123",
                user_email="test@example.com",
                current_user="tester",
                token="mocktoken",
            )

        assert exc_info.value.status_code == 500
        assert "Unsupported file type" in str(exc_info.value.detail)

    # @pytest.mark.asyncio
    # async def test_handle_get_requirements_file_successful(self, mocker):
    #     """Test fetching requirements file successfully."""
    #     mock_read = AsyncMock(return_value=b'[{"REQ_ID":"1","REQ_TEXT":"abc"}]')
    #     mocker.patch(
    #         "api.v1.user_flow.user_flow_handler.read_from_blob_storage", mock_read
    #     )
    #     result = await handle_get_requirements_file(
    #         usecase_config_id="uc123",
    #         user_email="test@example.com",
    #     )
    #     assert isinstance(result, list)
    #     assert result[0]["REQ_ID"] == "1"
    #     assert result[0]["REQ_TEXT"] == "abc"
    #     mock_read.assert_awaited_once()

    async def test_handle_get_requirements_file_exception(self, mocker):
        """Test handle_get_requirements_file with exception."""
        # Mock get_space_file to raise exception (lines 981-983)
        mock_get_space_file = AsyncMock(side_effect=Exception("File access error"))
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.get_space_file", mock_get_space_file
        )

        with pytest.raises(HTTPException) as exc_info:
            await handle_get_requirements_file(
                ucid="uc123", project_name="TestProject", token="test_token"
            )

        # Assertions for exception handling (lines 981-983)
        assert exc_info.value.status_code == 500
        assert "Error retrieving requirements file" in str(exc_info.value.detail)

    async def test_handle_download_similar_requirements_file_exception(self, mocker):
        """Test handle_download_similar_requirements_file with exception."""
        # Mock successful metadata lookups first
        mock_get_metadata = AsyncMock()
        mock_get_metadata.side_effect = ["test_node_id", "TestProject"]
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.get_metadata_lookup", mock_get_metadata
        )

        # Mock get_from_blob_storage to raise exception (lines 1050-1052)
        mock_get_blob = AsyncMock(side_effect=Exception("File not found"))
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.get_from_blob_storage", mock_get_blob
        )

        result = await handle_download_similar_requirements_file(
            uc_id="uc123",
            user_email="test@example.com",
            token="mocktoken",
        )

        # Assertions for exception handling (lines 1027-1035) - returns 404 for blob storage errors
        assert result.status_code == 500
        response_content = result.body.decode()
        assert (
            "File not found" in response_content
            or "Error in handle_download_similar_requirements_file" in response_content
        )

    async def test_handle_trigger_pipeline_parameter_parsing(self, mocker):
        """Test handle_trigger_pipeline with parameter parsing."""
        # Mock successful operations
        mock_log_user_data = AsyncMock()
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.log_user_data", mock_log_user_data
        )

        mock_setup_adf = MagicMock()
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.setup_adf_client", mock_setup_adf
        )

        mock_trigger = AsyncMock(return_value="pipeline_run_123")
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.trigger_adf_requirements_pipeline",
            mock_trigger,
        )

        # Test string parameter parsing (lines 1101-1119)
        result = await handle_trigger_pipeline(
            uc_id="uc123",
            modules='["module1", "module2"]',  # String format
            threshold=0.8,
            base_projects='["project1"]',  # String format
            attributes='[{"attr": "value"}]',  # String format
            lower_threshold=0.1,
            compare_id=False,
            user_name="test@example.com",
            top_k=5,
            current_user_name="test_user",
            attribute_values='[{"attr": "val"}]',  # String format
            project_name="TestProject",
            column_mapping='{"requirement_id": "ID", "requirement": "Description", "additional_text": "Extra"}',
            override_import_tags="{}",
            user_id="test_user_id",
            gb_bu_list=["test_gb_bu"],
            token="mocktoken",
        )

        # Assertions for successful parameter parsing and execution (lines 1101-1148)
        assert result["pipeline_run_id"] == "pipeline_run_123"
        assert result["status"] == "Requirements Pipeline triggered successfully"
        assert "timestamp" in result

    async def test_handle_trigger_pipeline_modules_int_conversion(self, mocker):
        """Test handle_trigger_pipeline with modules as int conversion."""
        # Mock successful operations
        mock_log_user_data = AsyncMock()
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.log_user_data", mock_log_user_data
        )

        mock_setup_adf = MagicMock()
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.setup_adf_client", mock_setup_adf
        )

        mock_trigger = AsyncMock(return_value="pipeline_run_123")
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.trigger_adf_requirements_pipeline",
            mock_trigger,
        )
        result = await handle_trigger_pipeline(
            uc_id="uc123",
            modules="5",  # Will be parsed as int, then converted to list
            threshold=0.8,
            base_projects='["project1"]',
            attributes='[{"attr": "value"}]',
            lower_threshold=0.1,
            compare_id=False,
            user_name="test@example.com",
            top_k=5,
            current_user_name="test_user",
            column_mapping='{"requirement_id": "ID", "requirement": "Description", "additional_text": "Extra"}',
            override_import_tags="{}",
            user_id="test_user_id",
            gb_bu_list=["test_gb_bu"],
            token="mocktoken",
        )

        assert result["pipeline_run_id"] == "pipeline_run_123"

    # async def test_handle_trigger_pipeline_exception(self, mocker):
    #     """Test handle_trigger_pipeline with exception."""
    #     # Mock log_user_data to raise exception
    #     mock_log_user_data = AsyncMock(side_effect=Exception("Logging error"))
    #     mocker.patch(
    #         "api.v1.user_flow.user_flow_handler.log_user_data", mock_log_user_data
    #     )

    #     with pytest.raises(HTTPException) as exc_info:
    #         await handle_trigger_pipeline(
    #             uc_id="uc123",
    #             modules='["module1"]',
    #             threshold=0.8,
    #             base_projects='["project1"]',
    #             attributes='[{"attr": "value"}]',
    #             lower_threshold=0.1,
    #             compare_id=False,
    #             user_name="test@example.com",
    #             top_k=5,
    #             current_user_name="test_user",
    #         )

    #     # Assertions for exception handling
    #     assert exc_info.value.status_code == 500
    #     assert "Failed to trigger requirements pipeline" in str(exc_info.value.detail)

    @pytest.mark.asyncio
    async def test_handle_get_pipeline_progress_exception(self, mocker):
        """Test handle_get_pipeline_progress with exception."""
        # Mock setup_adf_client to raise exception (lines 1182-1196)
        mock_setup_adf = MagicMock(side_effect=Exception("ADF setup error"))
        mocker.patch(
            "api.v1.user_flow.user_flow_handler.setup_adf_client", mock_setup_adf
        )

        with pytest.raises(HTTPException) as exc_info:
            await handle_get_pipeline_progress("run_123")

        # Assertions for exception handling (lines 1194-1196)
        assert exc_info.value.status_code == 500
        assert "Failed to retrieve pipeline progress" in str(exc_info.value.detail)


if __name__ == "__main__":
    pytest.main(["-v"])

