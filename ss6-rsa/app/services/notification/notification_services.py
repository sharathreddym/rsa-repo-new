import time
import json
import requests
from threading import Lock
from typing import List, Dict, Any, Tuple, Optional
from loguru import logger

from core.config.environment import env


class CustomTokenManager:
    """
    Singleton class that manages OAuth tokens for Microsoft Graph API authentication.

    This class handles token acquisition, caching, and automatic renewal for
    Microsoft Graph API access tokens.
    """

    _instance = None
    _lock = Lock()  # Ensures thread safety

    def __new__(cls):
        if not cls._instance:
            cls._instance = super(CustomTokenManager, cls).__new__(cls)
            cls._instance.token = None
            cls._instance.expiry_time = 0  # Stores token expiry time
        return cls._instance

    def __init__(self):
        """Initialize token and expiry time"""
        if not hasattr(self, "token"):  # Prevent re-initialization in singleton pattern
            self.token = None
            self.expiry_time = 0

    def _fetch_new_token(self):
        """Fetch a new token from the Microsoft authentication API"""
        try:
            auth_url = env.GENERATE_TOKEN_URL
            payload = {
                "client_id": env.CLIENT_ID,
                "client_secret": env.CLIENT_KEY,
                "scope": env.SCOPE,
                "grant_type": "client_credentials",
            }

            response = requests.post(auth_url, data=payload, timeout=600)
            if response.status_code == 200:
                data = response.json()
                self.token = f"{data['access_token']}"
                self.expiry_time = (
                    time.time() + data.get("expires_in") - 60
                )  # 60s buffer
                logger.info("Successfully fetched new authentication token")
                return True
            else:
                logger.error(
                    f"Failed to fetch token: Status {response.status_code}, Response: {response.text}"
                )
                return False

        except Exception as e:
            logger.exception(f"Error fetching authentication token: {str(e)}")
            return False

    def get_token(self) -> Optional[str]:
        """
        Returns a valid token, fetching a new one if expired or not present.

        Returns:
            Optional[str]: The authentication token or None if token acquisition fails
        """
        with self._lock:
            if not self.token or time.time() >= self.expiry_time:
                success = self._fetch_new_token()
                if not success:
                    return None
            return self.token


class CustomNotificationService:
    """
    Service for sending custom email notifications to specific users.

    This service allows sending targeted email notifications with custom messages
    to specified recipients without relying on the SS5 API.
    """

    def __init__(self):
        """Initialize the custom notification service"""
        logger.info("Custom Notification Service initiated")
        self.token_manager = CustomTokenManager()

    @staticmethod
    def create_hyperlink(url: str, display_text: str) -> str:
        """
        Create an HTML hyperlink for use in email messages.

        Args:
            url (str): The URL to link to
            display_text (str): The text to display for the hyperlink

        Returns:
            str: HTML formatted hyperlink
        """
        return f'<a href="{url}">{display_text}</a>'

    @staticmethod
    def create_button(url: str, button_text: str) -> str:
        """
        Create an HTML button-styled link for use in email messages.

        Args:
            url (str): The URL to link to
            button_text (str): The text to display on the button

        Returns:
            str: HTML formatted button
        """
        return f'<a href="{url}" class="button" style="display: inline-block; padding: 8px 16px; background-color: #0078D4; color: white !important; border-radius: 4px; text-decoration: none; margin: 10px 0;">{button_text}</a>'

    @staticmethod
    def format_html_email(message_content: str, include_footer: bool = True) -> str:
        """
        Format an email message with proper HTML structure and styling.

        Args:
            message_content (str): The main content of the email, can contain HTML
            include_footer (bool): Whether to include a standard footer

        Returns:
            str: Fully formatted HTML email
        """
        footer_html = ""
        if include_footer:
            footer_html = """
            <div style="margin-top: 20px; padding-top: 10px; border-top: 1px solid #ddd; color: #666; font-size: 12px;">
                <p>This is an automated message from the Midas System. Please do not reply to this email.</p>
            </div>
            """

        return f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <style>
                body {{
                    font-family: Arial, sans-serif;
                    color: #333;
                    line-height: 1.6;
                }}
                a {{
                    color: #0078D4;
                    text-decoration: none;
                }}
                a:hover {{
                    text-decoration: underline;
                }}
                .container {{
                    max-width: 600px;
                    margin: 0 auto;
                    padding: 20px;
                }}
                .button {{
                    display: inline-block;
                    padding: 8px 16px;
                    background-color: #0078D4;
                    color: white !important;
                    border-radius: 4px;
                    text-decoration: none;
                    margin: 10px 0;
                }}
                .button:hover {{
                    background-color: #005a9e;
                }}
            </style>
        </head>
        <body>
            <div class="container">
                {message_content}
                {footer_html}
            </div>
        </body>
        </html>
        """

    def send_custom_email(
        self,
        subject: str,
        message: str,
        recipients: List[str],
        cc_recipients: Optional[List[str]] = None,
        priority: str = "normal",
        report_url: Optional[str] = None,
        token: Optional[str] = None,
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        Send custom email notification to specified recipients.

        Args:
            subject (str): The email subject
            message (str): The email message content
            recipients (List[str]): List of recipient email addresses
            cc_recipients (Optional[List[str]]): Optional list of CC recipients
            priority (str): The priority level (low, normal, high)
            report_url (Optional[str]): Optional URL to include as a download button
        Returns:
            Tuple[bool, Dict[str, Any]]: Success status and response details
        """
        try:
            if not recipients:
                logger.error("No recipients provided for email notification")
                return False, {"error": "No recipients specified"}

            # Get authentication token from token manager for Microsoft Graph API
            token = self.token_manager.get_token()
            if not token:
                logger.error("Failed to get authentication token")
                return False, {"error": "Authentication failed"}

            # Determine sending URI from environment settings
            sender_uri = json.loads(env.URI_SENDER_CC_DETAILS).get("URI")
            if not sender_uri:
                logger.error("No sender URI configured in environment")
                return False, {"error": "Sender URI not configured"}

            # Prepare headers with authentication token
            headers = {"Authorization": token, "Content-Type": "application/json"}

            # Check if message contains the specific text pattern and add hyperlink to "here"
            # Use the provided URL, or extract from environment, or use a default
            content = message
            if report_url:
                button_html = self.create_button(report_url, "Download Report")
                # Insert the button above the footer by combining message and button
                content = f"{message}<br>{button_html}"

            # Format email content
            content = self.format_html_email(content, include_footer=True)

            # Set content type based on whether HTML formatting is requested
            content_type = "HTML"

            # Create email body payload
            email_body = {
                "message": {
                    "subject": subject,
                    "body": {"contentType": content_type, "content": content},
                    "toRecipients": [
                        {"emailAddress": {"address": email}} for email in recipients
                    ],
                    "importance": priority,
                }
            }

            # Add CC recipients if provided
            if cc_recipients and len(cc_recipients) > 0:
                email_body["message"]["ccRecipients"] = [
                    {"emailAddress": {"address": email}} for email in cc_recipients
                ]

            # Send email via Microsoft Graph API
            response = requests.post(
                sender_uri,
                headers=headers,
                data=json.dumps(email_body),
                timeout=600,
            )

            # Process response
            if response.status_code == 202:
                logger.info(
                    f"Custom email notification sent successfully to {len(recipients)} recipients"
                )
                return {"status": "success", "message": "Email sent successfully"}
            else:
                logger.error(
                    f"Failed to send email notification: Status {response.status_code}, Response: {response.text}"
                )
                return {
                    "status": "error",
                    "message": f"Failed to send email: {response.text}",
                    "code": response.status_code,
                }

        except Exception as e:
            logger.exception(f"Error sending custom email notification: {str(e)}")
            return {"status": "error", "message": str(e)}

