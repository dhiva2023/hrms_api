import email  # Unused? Remove if not needed
from fastapi import APIRouter, HTTPException, Depends

from signup.utils import get_db, trial_collection
from .models import SendOtpRequest, VerifyOtpRequest, ResendOtpRequest, OTPResponse
from .utils import generate_and_store_otp, verify_otp, resend_otp
from .email_services import EmailService
from signup.utils import create_access_token
import logging

router = APIRouter()
logger = logging.getLogger(__name__)

def get_email_service():
    return EmailService()

async def get_domain_id_by_email(email: str) -> str:
    """
    Get the domain_id of an existing trial signup.
    Raises 404 if the email is not signed up yet.
    """
    coll = trial_collection()
    user = await coll.find_one({"email": email}, {"domain_id": 1})
    if not user or not user.get("domain_id"):
        raise HTTPException(status_code=404, detail="Email not registered for trial")
    return user["domain_id"]


@router.post("/send-otp", response_model=OTPResponse)
async def send_otp(request: SendOtpRequest, email_service: EmailService = Depends(get_email_service)):
    domain_id = await get_domain_id_by_email(request.email)
    otp = await generate_and_store_otp(request.email, domain_id)
    email_service.send_otp(request.email, otp)
    return OTPResponse(message="OTP sent successfully", success=True)

@router.post("/verify-otp", response_model=OTPResponse)
async def verify_otp_endpoint(request: VerifyOtpRequest):
    domain_id = await get_domain_id_by_email(request.email)
    success = await verify_otp(request.email, domain_id, request.otp)
    if success:
        access_token = create_access_token({"sub": request.email, "domain_id": domain_id})
        logger.info(f"Generated access token for {request.email}: {access_token}")
        return OTPResponse(
            message="OTP verified successfully", 
            success=True, 
            access_token=access_token
        )
    raise HTTPException(status_code=400, detail="Invalid or expired OTP")

@router.post("/resend-otp", response_model=OTPResponse)
async def resend_otp_endpoint(request: ResendOtpRequest, email_service: EmailService = Depends(get_email_service)):
    try:
        logger.info(f"Resending OTP to {request.email}")
        domain_id = request.domain_id or await get_domain_id_by_email(request.email)
        otp = await resend_otp(request.email, domain_id)
        email_service.send_otp(request.email, otp)
        return OTPResponse(message="OTP resent successfully", success=True)
    except Exception as e:
        logger.error(f"Failed to resend OTP: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to resend OTP: {str(e)}")