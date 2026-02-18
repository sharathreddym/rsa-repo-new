import json
import time
import pytest
from unittest.mock import MagicMock, patch
import importlib.util
import sys
import os

# Add the app directory to sys.path for imports
app_path = os.path.join(os.path.dirname(__file__), "..", "..", "..", "app")
sys.path.insert(0, os.path.abspath(app_path))

# Load the notification_services module directly
notification_services_path = os.path.join(
    app_path, "services", "notification", "notification_services.py"
)


# Mock the environment module before importing
class MockEnv:
    GENERATE_TOKEN_URL = "https://test.com/token"
    CLIENT_ID = "test_client_id"
    CLIENT_KEY = "test_client_key"
    SCOPE = "test_scope"
    URI_SENDER_CC_DETAILS = '{"URI": "https://graph.microsoft.com/v1.0/me/sendMail"}'


# Mock imports that might not be available
sys.modules["core.config.environment"] = MagicMock()
sys.modules["loguru"] = MagicMock()

# Import with mocked dependencies
with patch.dict("sys.modules", {"core.config.environment": MagicMock(env=MockEnv())}):
    # Now we can import the classes
    spec = importlib.util.spec_from_file_location(
        "notification_services", notification_services_path
    )
    notification_services = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(notification_services)

    CustomTokenManager = notification_services.CustomTokenManager
    CustomNotificationService = notification_services.CustomNotificationService


class TestCustomTokenManager:
    """Test suite for CustomTokenManager."""

    def test_singleton_pattern(self):
        """Test that CustomTokenManager follows singleton pattern."""
        manager1 = CustomTokenManager()
        manager2 = CustomTokenManager()
        assert manager1 is manager2

    @patch.object(notification_services.requests, "post")
    @patch("services.notification.notification_services.env")
    def test_fetch_new_token_success(self, mock_env, mock_post):
        """Test successful token fetching."""
        # Setup environment variables
        mock_env.GENERATE_TOKEN_URL = "https://test.com/token"
        mock_env.CLIENT_ID = "test_client_id"
        mock_env.CLIENT_KEY = "test_client_key"
        mock_env.SCOPE = "test_scope"

        # Setup mock response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "access_token": "test_token_123",
            "expires_in": 3600,
        }
        mock_post.return_value = mock_response

        # Create new instance and test
        manager = CustomTokenManager()
        # Reset singleton state for test
        manager.token = None
        manager.expiry_time = 0

        result = manager._fetch_new_token()

        assert result is True
        assert manager.token == "test_token_123"
        assert manager.expiry_time > time.time()

        # Verify the request was made correctly
        mock_post.assert_called_once_with(
            "https://test.com/token",
            data={
                "client_id": "test_client_id",
                "client_secret": "test_client_key",
                "scope": "test_scope",
                "grant_type": "client_credentials",
            },
            timeout=600,
        )

    @patch("requests.post")
    def test_fetch_new_token_failure(self, mock_post):
        """Test token fetching failure."""
        # Setup mock response with error
        mock_response = MagicMock()
        mock_response.status_code = 400
        mock_response.text = "Bad Request"
        mock_post.return_value = mock_response

        manager = CustomTokenManager()
        # Reset singleton state for test
        manager.token = None
        manager.expiry_time = 0

        result = manager._fetch_new_token()

        assert result is False
        assert manager.token is None

    @patch("requests.post")
    def test_fetch_new_token_exception(self, mock_post):
        """Test token fetching with exception."""
        # Setup mock to raise exception
        mock_post.side_effect = Exception("Network error")

        manager = CustomTokenManager()
        # Reset singleton state for test
        manager.token = None
        manager.expiry_time = 0

        result = manager._fetch_new_token()

        assert result is False
        assert manager.token is None

    @patch.object(CustomTokenManager, "_fetch_new_token")
    def test_get_token_valid_token(self, mock_fetch):
        """Test get_token when token is valid."""
        manager = CustomTokenManager()
        # Set up valid token
        manager.token = "valid_token"
        manager.expiry_time = time.time() + 3600

        token = manager.get_token()

        assert token == "valid_token"
        mock_fetch.assert_not_called()

    @patch.object(CustomTokenManager, "_fetch_new_token")
    def test_get_token_expired_token(self, mock_fetch):
        """Test get_token when token is expired."""
        # Setup mock to return successful fetch
        mock_fetch.return_value = True

        manager = CustomTokenManager()
        # Set up expired token
        manager.token = "expired_token"
        manager.expiry_time = time.time() - 100

        # After fetch, set new token
        def set_new_token():
            manager.token = "new_token"
            return True

        mock_fetch.side_effect = set_new_token

        token = manager.get_token()

        assert token == "new_token"
        mock_fetch.assert_called_once()

    @patch.object(CustomTokenManager, "_fetch_new_token")
    def test_get_token_no_token(self, mock_fetch):
        """Test get_token when no token exists."""
        # Setup mock to return successful fetch
        mock_fetch.return_value = True

        manager = CustomTokenManager()
        # Reset to no token
        manager.token = None
        manager.expiry_time = 0

        # After fetch, set new token
        def set_new_token():
            manager.token = "new_token"
            return True

        mock_fetch.side_effect = set_new_token

        token = manager.get_token()

        assert token == "new_token"
        mock_fetch.assert_called_once()

    @patch.object(CustomTokenManager, "_fetch_new_token")
    def test_get_token_fetch_failure(self, mock_fetch):
        """Test get_token when token fetch fails."""
        # Setup mock to return failure
        mock_fetch.return_value = False

        manager = CustomTokenManager()
        # Reset to no token
        manager.token = None
        manager.expiry_time = 0

        token = manager.get_token()

        assert token is None
        mock_fetch.assert_called_once()


class TestCustomNotificationService:
    """Test suite for CustomNotificationService."""

    def test_init(self):
        """Test CustomNotificationService initialization."""
        service = CustomNotificationService()
        assert isinstance(service.token_manager, CustomTokenManager)

    def test_create_hyperlink(self):
        """Test create_hyperlink static method."""
        url = "https://example.com"
        display_text = "Click here"

        result = CustomNotificationService.create_hyperlink(url, display_text)

        expected = '<a href="https://example.com">Click here</a>'
        assert result == expected

    def test_create_button(self):
        """Test create_button static method."""
        url = "https://example.com"
        button_text = "Download"

        result = CustomNotificationService.create_button(url, button_text)

        assert 'href="https://example.com"' in result
        assert "Download" in result
        assert 'class="button"' in result
        assert "background-color: #0078D4" in result

    def test_format_html_email_with_footer(self):
        """Test format_html_email with footer."""
        message_content = "<p>Test message</p>"

        result = CustomNotificationService.format_html_email(
            message_content, include_footer=True
        )

        assert "<!DOCTYPE html>" in result
        assert "<p>Test message</p>" in result
        assert "automated message from the Midas System" in result
        assert "font-family: Arial" in result

    def test_format_html_email_without_footer(self):
        """Test format_html_email without footer."""
        message_content = "<p>Test message</p>"

        result = CustomNotificationService.format_html_email(
            message_content, include_footer=False
        )

        assert "<!DOCTYPE html>" in result
        assert "<p>Test message</p>" in result
        assert "automated message from the Midas System" not in result

    @patch.object(CustomTokenManager, "get_token")
    @patch("services.notification.notification_services.env")
    @patch.object(notification_services.requests, "post")
    def test_send_custom_email_success(self, mock_post, mock_env, mock_get_token):
        """Test successful email sending."""
        # Setup mocks
        mock_get_token.return_value = "Bearer test_token"
        mock_env.URI_SENDER_CC_DETAILS = (
            '{"URI": "https://graph.microsoft.com/v1.0/me/sendMail"}'
        )

        mock_response = MagicMock()
        mock_response.status_code = 202
        mock_post.return_value = mock_response

        service = CustomNotificationService()

        result = service.send_custom_email(
            subject="Test Subject",
            message="Test message",
            recipients=["test@example.com"],
            cc_recipients=["cc@example.com"],
            priority="high",
            token="test_bearer_token",
        )

        assert result == {"status": "success", "message": "Email sent successfully"}
        mock_post.assert_called_once()

        # Verify the request payload
        call_args = mock_post.call_args
        assert call_args[0][0] == "https://graph.microsoft.com/v1.0/me/sendMail"

        payload = json.loads(call_args[1]["data"])
        assert payload["message"]["subject"] == "Test Subject"
        assert payload["message"]["importance"] == "high"
        assert len(payload["message"]["toRecipients"]) == 1
        assert len(payload["message"]["ccRecipients"]) == 1

    @patch.object(CustomTokenManager, "get_token")
    def test_send_custom_email_no_recipients(self, mock_get_token):
        """Test email sending with no recipients."""
        mock_get_token.return_value = "Bearer test_token"

        service = CustomNotificationService()

        success, result = service.send_custom_email(
            subject="Test Subject", message="Test message", recipients=[]
        )

        assert success is False
        assert result["error"] == "No recipients specified"

    @patch.object(CustomTokenManager, "get_token")
    def test_send_custom_email_no_token(self, mock_get_token):
        """Test email sending when token is not available."""
        mock_get_token.return_value = None

        service = CustomNotificationService()

        success, result = service.send_custom_email(
            subject="Test Subject",
            message="Test message",
            recipients=["test@example.com"],
        )

        assert success is False
        assert result["error"] == "Authentication failed"

    @patch.object(CustomTokenManager, "get_token")
    @patch.object(notification_services, "env")
    def test_send_custom_email_no_sender_uri(self, mock_env, mock_get_token):
        """Test email sending when sender URI is not configured."""
        mock_get_token.return_value = "Bearer test_token"
        mock_env.URI_SENDER_CC_DETAILS = "{}"  # Empty JSON

        service = CustomNotificationService()

        success, result = service.send_custom_email(
            subject="Test Subject",
            message="Test message",
            recipients=["test@example.com"],
        )

        assert success is False
        assert result["error"] == "Sender URI not configured"

    @patch.object(CustomTokenManager, "get_token")
    @patch("services.notification.notification_services.env")
    @patch.object(notification_services.requests, "post")
    def test_send_custom_email_with_report_url(
        self, mock_post, mock_env, mock_get_token
    ):
        """Test email sending with report URL."""
        # Setup mocks
        mock_get_token.return_value = "Bearer test_token"
        mock_env.URI_SENDER_CC_DETAILS = (
            '{"URI": "https://graph.microsoft.com/v1.0/me/sendMail"}'
        )

        mock_response = MagicMock()
        mock_response.status_code = 202
        mock_post.return_value = mock_response

        service = CustomNotificationService()

        result = service.send_custom_email(
            subject="Test Subject",
            message="Test message",
            recipients=["test@example.com"],
            report_url="https://example.com/report",
            token="test_bearer_token",
        )

        assert result == {"status": "success", "message": "Email sent successfully"}

        # Verify the report URL was included in the content
        call_args = mock_post.call_args
        payload = json.loads(call_args[1]["data"])
        content = payload["message"]["body"]["content"]
        assert "https://example.com/report" in content
        assert "Download Report" in content

    @patch.object(CustomTokenManager, "get_token")
    @patch("services.notification.notification_services.env")
    @patch.object(notification_services.requests, "post")
    def test_send_custom_email_api_failure(self, mock_post, mock_env, mock_get_token):
        """Test email sending when API returns error."""
        # Setup mocks
        mock_get_token.return_value = "Bearer test_token"
        mock_env.URI_SENDER_CC_DETAILS = (
            '{"URI": "https://graph.microsoft.com/v1.0/me/sendMail"}'
        )

        mock_response = MagicMock()
        mock_response.status_code = 400
        mock_response.text = "Bad Request"
        mock_post.return_value = mock_response

        service = CustomNotificationService()

        result = service.send_custom_email(
            subject="Test Subject",
            message="Test message",
            recipients=["test@example.com"],
            token="test_bearer_token",
        )

        assert result["status"] == "error"
        assert result["code"] == 400
        assert "Failed to send email" in result["message"]

    @patch.object(CustomTokenManager, "get_token")
    @patch("services.notification.notification_services.env")
    @patch.object(notification_services.requests, "post")
    def test_send_custom_email_exception(self, mock_post, mock_env, mock_get_token):
        """Test email sending when exception occurs."""
        # Setup mocks
        mock_get_token.return_value = "Bearer test_token"
        mock_env.URI_SENDER_CC_DETAILS = (
            '{"URI": "https://graph.microsoft.com/v1.0/me/sendMail"}'
        )

        mock_post.side_effect = Exception("Network error")

        service = CustomNotificationService()

        result = service.send_custom_email(
            subject="Test Subject",
            message="Test message",
            recipients=["test@example.com"],
            token="test_bearer_token",
        )

        assert result["status"] == "error"
        assert "Network error" in result["message"]

    @patch.object(CustomTokenManager, "get_token")
    @patch("services.notification.notification_services.env")
    @patch.object(notification_services.requests, "post")
    def test_send_custom_email_no_cc_recipients(
        self, mock_post, mock_env, mock_get_token
    ):
        """Test email sending without CC recipients."""
        # Setup mocks
        mock_get_token.return_value = "Bearer test_token"
        mock_env.URI_SENDER_CC_DETAILS = (
            '{"URI": "https://graph.microsoft.com/v1.0/me/sendMail"}'
        )

        mock_response = MagicMock()
        mock_response.status_code = 202
        mock_post.return_value = mock_response

        service = CustomNotificationService()

        result = service.send_custom_email(
            subject="Test Subject",
            message="Test message",
            recipients=["test@example.com"],
            cc_recipients=None,  # No CC recipients
            token="test_bearer_token",
        )

        assert result == {"status": "success", "message": "Email sent successfully"}

        # Verify no CC recipients in payload
        call_args = mock_post.call_args
        payload = json.loads(call_args[1]["data"])
        assert "ccRecipients" not in payload["message"]

    @patch.object(CustomTokenManager, "get_token")
    @patch("services.notification.notification_services.env")
    @patch.object(notification_services.requests, "post")
    def test_send_custom_email_empty_cc_recipients(
        self, mock_post, mock_env, mock_get_token
    ):
        """Test email sending with empty CC recipients list."""
        # Setup mocks
        mock_get_token.return_value = "Bearer test_token"
        mock_env.URI_SENDER_CC_DETAILS = (
            '{"URI": "https://graph.microsoft.com/v1.0/me/sendMail"}'
        )

        mock_response = MagicMock()
        mock_response.status_code = 202
        mock_post.return_value = mock_response

        service = CustomNotificationService()

        result = service.send_custom_email(
            subject="Test Subject",
            message="Test message",
            recipients=["test@example.com"],
            cc_recipients=[],  # Empty CC recipients
            token="test_bearer_token",
        )

        assert result == {"status": "success", "message": "Email sent successfully"}

        # Verify no CC recipients in payload
        call_args = mock_post.call_args
        payload = json.loads(call_args[1]["data"])
        assert "ccRecipients" not in payload["message"]


if __name__ == "__main__":
    pytest.main(["-v", __file__])

