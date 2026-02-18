"""
Additional test cases to improve coverage for gb_admin_service.py
This file contains tests for previously uncovered code paths.
"""

import json
import uuid
import pytest
from unittest.mock import AsyncMock, MagicMock
from fastapi.exceptions import HTTPException
import copy
from _paths import parent_path

from services.gb_admin_flow.gb_admin_service import GBAdminService
from services.gb_admin_flow.gb_admin_servicemodels import BaseProject
from core.config.environment import env

# To remove the import error
parent_path = parent_path


class TestGBAdminServiceAdditionalCoverage:
    """Additional test cases for improving gb_admin_service.py coverage."""

    @pytest.mark.asyncio
    async def test_get_phase_id_by_rank_success(self, mocker):
        """Test successful retrieval of phase id by rank (lines 85-114)."""
        # Mock execute_crud_operations
        mock_phase_id = str(uuid.uuid4())
        mocker.patch(
            "services.gb_admin_flow.gb_admin_service.execute_crud_operations",
            return_value=(True, [{"id": mock_phase_id}]),
        )

        service = GBAdminService()
        result = await service.get_phase_id_by_rank("3", token="mock_token")

        assert result == mock_phase_id

    @pytest.mark.asyncio
    async def test_get_phase_id_by_rank_exception(self, mocker):
        """Test get_phase_id_by_rank exception handling (lines 110-111)."""
        # Mock execute_crud_operations to raise exception
        mocker.patch(
            "services.gb_admin_flow.gb_admin_service.execute_crud_operations",
            side_effect=Exception("Database error"),
        )

        service = GBAdminService()

        with pytest.raises(Exception, match="Database error"):
            await service.get_phase_id_by_rank("3", token="mock_token")

    @pytest.mark.asyncio
    async def test_add_phases_exception(self, mocker):
        """Test add_phases exception handling (lines 227-228)."""
        service = GBAdminService()

        # Mock get_phase_id_by_name to raise exception
        mocker.patch.object(
            service,
            "get_phase_id_by_name",
            side_effect=Exception("Phase not found"),
        )

        project_mapping = {"requirement": {}}

        with pytest.raises(Exception, match="Phase not found"):
            await service.add_phases(
                project_mapping,
                "requirement",
                "SYS.2 Requirements Analysis",
                token="mock_token",
            )

    @pytest.mark.asyncio
    async def test_add_base_projects_rank_navigation(self, mocker):
        """Test add_base_projects navigation logic (covers lines 588-615)."""
        service = GBAdminService()
        node_id = uuid.uuid4()
        phase_id = uuid.uuid4()

        # Mock get_phase_id_by_rank first
        mocker.patch.object(
            service,
            "get_phase_id_by_rank",
            return_value=phase_id,
        )

        # Mock get_metadata_lookup for hierarchy navigation
        current_parent_id = str(uuid.uuid4())
        domain_id = str(uuid.uuid4())

        mocker.patch(
            "services.gb_admin_flow.gb_admin_service.get_metadata_lookup",
            AsyncMock(
                side_effect=[
                    # First call: current node info (rank 5 - project)
                    {
                        "response": [
                            {
                                "node_type_id": "node_type_5",
                                "parent_id": current_parent_id,
                            }
                        ]
                    },
                    # Second call: parent node details (rank 4 - sub_domain)
                    {
                        "response": [
                            {
                                "id": current_parent_id,
                                "node_type_id": "node_type_4",
                                "parent_id": domain_id,
                            }
                        ]
                    },
                    # Third call: node types
                    {
                        "response": [
                            {"id": "node_type_3", "rank": 3},
                            {"id": "node_type_4", "rank": 4},
                            {"id": "node_type_5", "rank": 5},
                        ]
                    },
                    # Fourth call: sub-domains under domain
                    {"response": [{"id": current_parent_id, "name": "SubDomain1"}]},
                    # Fifth call: projects under sub-domain
                    {"response": [{"id": str(uuid.uuid4()), "name": "Project1"}]},
                ]
            ),
        )

        # Mock execute_crud_operations for space metadata
        mocker.patch(
            "services.gb_admin_flow.gb_admin_service.execute_crud_operations",
            AsyncMock(return_value=(True, [])),
        )

        result = await service.add_base_projects(
            node_id=node_id, phase_rank=5, token="mock_token"
        )

        # Should return a list (possibly empty)
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_match_rsa_config_no_requirement_key(self, mocker):
        """Test match_rsa_config when requirement key doesn't exist (lines 935-937)."""
        service = GBAdminService()

        out = {"other_data": {}}  # No 'requirement' key
        rsa_json_format = {"constants": {}}

        result = await service.match_rsa_config(out, rsa_json_format)

        # Should return a copy of out without modification
        assert "other_data" in result
        assert "requirement" not in result

    @pytest.mark.asyncio
    async def test_match_rsa_attributes_config_no_project_languages(self, mocker):
        """Test match_rsa_attributes_config without project_languages (lines 1089-1103)."""
        service = GBAdminService()

        out = {
            "requirement": {"fields": {"ID": [{"name": "id_field", "selected": False}]}}
        }
        rsa_json_format = {
            "constants": {"ID": ["id_field"]}
            # No project_languages key
        }

        result = await service.match_rsa_attributes_config(out, rsa_json_format)

        assert "requirement" in result
        assert result["rsa_config_exists"] is True
        # Should not have project_languages in result
        assert "project_languages" not in result or not result.get("project_languages")

    @pytest.mark.asyncio
    async def test_fetch_rsa_space_info_non_software_engineering(self, mocker):
        """Test fetch_rsa_space_info with non-Software Engineering system (lines 1180-1186)."""
        service = GBAdminService()
        node_id = uuid.uuid4()

        # Mock get_metadata_lookup
        mocker.patch(
            "services.gb_admin_flow.gb_admin_service.get_metadata_lookup",
            return_value="Test Node",
        )

        # Mock get_phase_id_by_name
        mock_phase_id = uuid.uuid4()
        mocker.patch.object(
            service,
            "get_phase_id_by_name",
            return_value=mock_phase_id,
        )

        status, result = await service.fetch_rsa_space_info(
            node_id=node_id,
            system_type="Hardware Engineering",  # Not Software Engineering
            phase_name="SYS.2 Requirements Analysis",
            phase_rank=2,
            token="mock_token",
        )

        assert status is True
        # For non-Software Engineering, result may be empty or minimal
        # The key point is it doesn't crash and logs the appropriate message

    @pytest.mark.asyncio
    async def test_fetch_rsa_space_info_no_base_projects_with_saved_config(
        self, mocker
    ):
        """Test fetch_rsa_space_info with saved config but no base projects (lines 1165-1175)."""
        service = GBAdminService()
        node_id = uuid.uuid4()

        # Mock get_metadata_lookup
        mocker.patch(
            "services.gb_admin_flow.gb_admin_service.get_metadata_lookup",
            return_value="Test Node",
        )

        # Mock get_phase_id_by_name
        mock_phase_id = uuid.uuid4()
        mocker.patch.object(
            service,
            "get_phase_id_by_name",
            return_value=mock_phase_id,
        )

        # Mock add_base_projects to return empty list
        mocker.patch.object(
            service,
            "add_base_projects",
            return_value=[],  # Returns empty list of BaseProject objects
        )

        # Mock fetch_rsa_saved_config_values with saved config
        mocker.patch.object(
            service,
            "fetch_rsa_saved_config_values",
            return_value=(True, {"constants": {}}),
        )

        # Mock add_columns to return proper structure
        mocker.patch.object(
            service,
            "add_columns",
            return_value={"requirement": {"fields": {}}},
        )

        # Mock match_rsa_config
        mocker.patch.object(
            service,
            "match_rsa_config",
            return_value={"requirement": {"fields": {}}},
        )

        status, result = await service.fetch_rsa_space_info(
            node_id=node_id,
            system_type="Software Engineering",
            phase_name="SYS.2 Requirements Analysis",
            phase_rank=2,
            token="mock_token",
        )

        assert status is True

    @pytest.mark.asyncio
    async def test_build_update_payload_long_description(self, mocker):
        """Test build_config_description with description > 500 chars (lines 1688, 1693-1697)."""
        service = GBAdminService()

        # Create json_data with many fields to generate long description
        json_data = {
            "project_id": str(uuid.uuid4()),
            "SYS.2 Requirements Analysis": {
                "ID": "field1",
                "Description": "field2",
                "Module": "field3",
                "AdditionalText": "field4",
            },
            "base_projects": [
                {"id": str(uuid.uuid4()), "name": f"Project {i}"} for i in range(20)
            ],
        }

        project_languages = [
            {"project_name": f"Project {i}", "language": "EN"} for i in range(20)
        ]

        description = service.build_config_description(
            json_data,
            phase_name="SYS.2 Requirements Analysis",
            project_languages=project_languages,
        )

        # Description should be truncated to 500 chars
        assert len(description) <= 500
        if len(description) == 500:
            assert description.endswith("...")

    @pytest.mark.asyncio
    async def test_build_config_description_exception_handling(self, mocker):
        """Test build_config_description exception handling (lines 1693-1697)."""
        service = GBAdminService()

        # Pass invalid data to trigger exception
        json_data = None  # This will cause an exception

        description = service.build_config_description(
            json_data,
            phase_name="SYS.2 Requirements Analysis",
        )

        # Should return default description with timestamp
        assert "Configuration update performed at" in description

    @pytest.mark.asyncio
    async def test_merge_project_languages_exception(self, mocker):
        """Test merge_project_languages exception handling."""
        service = GBAdminService()

        # Create data that will cause exception
        project_languages = "invalid"  # Not a list
        existing_constants = {}

        with pytest.raises(Exception):
            await service.merge_project_languages(
                project_languages=project_languages,
                existing_constants=existing_constants,
            )

    @pytest.mark.asyncio
    async def test_fetch_rsa_space_info_match_config_exception(self, mocker):
        """Test fetch_rsa_space_info when match_rsa_config raises exception (lines 1175)."""
        service = GBAdminService()
        node_id = uuid.uuid4()

        # Mock get_metadata_lookup
        mocker.patch(
            "services.gb_admin_flow.gb_admin_service.get_metadata_lookup",
            return_value="Test Node",
        )

        # Mock get_phase_id_by_name
        mock_phase_id = uuid.uuid4()
        mocker.patch.object(
            service,
            "get_phase_id_by_name",
            return_value=mock_phase_id,
        )

        # Mock add_base_projects to return list of BaseProject objects
        mock_base_project = BaseProject(
            id=str(uuid.uuid4()),
            name="Test Project",
            parent_info={"id": str(uuid.uuid4()), "name": "Parent"},
        )
        mocker.patch.object(
            service,
            "add_base_projects",
            return_value=[mock_base_project],
        )

        # Mock add_columns
        mocker.patch.object(
            service,
            "add_columns",
            return_value={"requirement": {"fields": {}}},
        )

        # Mock fetch_rsa_saved_config_values with saved config
        mocker.patch.object(
            service,
            "fetch_rsa_saved_config_values",
            return_value=(True, {"constants": {}}),
        )

        # Mock match_rsa_config to raise exception
        mocker.patch.object(
            service,
            "match_rsa_config",
            side_effect=Exception("Match config error"),
        )

        # Should still succeed despite exception in match_rsa_config
        status, result = await service.fetch_rsa_space_info(
            node_id=node_id,
            system_type="Software Engineering",
            phase_name="SYS.2 Requirements Analysis",
            phase_rank=2,
            token="mock_token",
        )

        assert status is True
        assert "requirement" in result

    @pytest.mark.asyncio
    async def test_get_space_obj_no_space_found(self, mocker):
        """Test get_space_obj when no space is found (lines 1233, 1248)."""
        service = GBAdminService()

        # Mock get_embedding_model_by_language to avoid actual HTTP call
        mocker.patch(
            "services.gb_admin_flow.gb_admin_service.get_embedding_model_by_language",
            AsyncMock(return_value="model_123"),
        )

        # Mock execute_crud_operations to return empty response
        mocker.patch(
            "services.gb_admin_flow.gb_admin_service.execute_crud_operations",
            AsyncMock(return_value=(False, [])),  # No space found
        )

        payload = {}

        result = await service.get_space_obj(
            space_id=str(uuid.uuid4()),
            node_id=None,
            space_name=None,
            language="EN",
            key="test_space",
            vectorstore_col="test_col",
            payload=payload,
            token="mock_token",
        )

        # Payload should remain unchanged when no space is found
        assert "test_space" not in result or result.get("test_space") is None

    @pytest.mark.asyncio
    async def test_convert_space_rsa_json_format_exception(self, mocker):
        """Test convert_space_rsa_json_format exception handling (lines 1254-1262)."""
        service = GBAdminService()

        json_data = {"invalid_key": "value"}
        system_type = "Software Engineering"
        phase_name = "SYS.2 Requirements Analysis"

        # Mock read_and_modify_space_data to raise exception
        mocker.patch.object(
            service,
            "read_and_modify_space_data",
            side_effect=Exception("Space data error"),
        )

        # Should raise exception
        with pytest.raises(Exception):
            await service.convert_space_rsa_json_format(
                json_data=json_data,
                system_type=system_type,
                phase_name=phase_name,
            )


class TestProcessFieldsWithConfig:
    """Test the _process_fields_with_config helper method."""

    def test_process_fields_with_config_skip_language(self):
        """Test that language key is skipped in _process_fields_with_config (lines 822-825)."""
        service = GBAdminService()

        fields = {
            "ID": [{"name": "id_field", "selected": False}],
            "language": [{"name": "EN", "selected": True}],  # Should be skipped
        }
        rsa_constants = {"ID": ["id_field"]}

        result = service._process_fields_with_config(fields, rsa_constants)

        # Language field should not be in result
        assert "language" not in result
        assert "ID" in result

    def test_process_fields_with_config_no_mapping_key(self):
        """Test _process_fields_with_config when mapping key doesn't exist (lines 807-825)."""
        service = GBAdminService()

        fields = {
            "UnmappedField": [{"name": "field1", "selected": False}],
            "ID": [{"name": "id_field", "selected": False}],
        }
        rsa_constants = {"ID": ["id_field"]}

        result = service._process_fields_with_config(fields, rsa_constants)

        # UnmappedField should be included as is (not skipped like language)
        assert "UnmappedField" in result
        assert "ID" in result


if __name__ == "__main__":
    pytest.main(["-v", __file__])

