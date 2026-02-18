from fastapi import APIRouter, Depends
from api.v1.notification.notification_datamodels import CustomNotification
from common.exceptions.decorators import exception_decorator
from services.notification.notification_services import CustomNotificationService
from services.authentication.auth_datamodels import TokenData
from services.authentication.auth_service import TokenValidator
from core.config.environment import env

router = APIRouter(
    prefix="/rsa/ss6",
    tags=["Notification"],
)


@router.post("/send-email")
@exception_decorator
async def send_custom_notification(
    notification_data: CustomNotification,
    current_user: TokenData = Depends(
        TokenValidator(
            required_roles=[
                env.PLATFORM_ADMIN_role,
                env.GB_ADMIN_role,
                env.USER_role,
                env.SUPERUSER_role,
                env.XC_SUPER_USER,
            ]
        )
    ),
) -> dict:
    """
    Send a custom email notification to specified recipients.

    Args:
        notification_data: Details of the notification including subject, message, recipients, cc_recipients, and priority
        current_user: The authenticated user information with bearer token

    Returns:
        dict: Success message with details of sent notification

    Raises:
        HTTPException: If there is an error sending the notification
    """
    notification_service = CustomNotificationService()
    return notification_service.send_custom_email(
        subject=notification_data.subject,
        message=notification_data.message,
        recipients=notification_data.recipients,
        cc_recipients=notification_data.cc_recipients,
        priority=notification_data.priority,
        report_url=notification_data.report_url,
        token=current_user.token,
    )

