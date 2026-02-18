from pydantic import BaseModel, Field, EmailStr
from typing import Optional, List


class CustomNotification(BaseModel):
    """Request model for custom user notifications"""

    # Required fields
    subject: str = Field(..., description="The subject of the notification email")
    message: str = Field(..., description="The message content of the notification")
    recipients: List[EmailStr] = Field(
        ..., description="List of email addresses to send the notification to"
    )

    # Optional fields

    report_url: Optional[str] = Field(
        default=None, description="Optional URL for the report"
    )

    cc_recipients: Optional[List[EmailStr]] = Field(
        default=None, description="Optional list of CC email addresses"
    )
    priority: str = Field(
        default="normal",
        description="The priority level of the notification (low, normal, high)",
    )

    class Config:
        schema_extra = {
            "example": {
                "subject": "Important Project Update",
                "message": "The project milestone has been updated. Please review the changes.",
                "recipients": ["user1@bosch.com", "user2@bosch.com"],
                "cc_recipients": ["manager@bosch.com"],
                "priority": "normal",
                "report_url": "https://example.com/report",
            }
        }

