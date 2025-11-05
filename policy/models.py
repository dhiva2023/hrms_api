from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import Optional


class PolicyBase(BaseModel):
    policy_name: str                                 
    alertsNotification: Optional[bool] = False
    alertsChat: Optional[bool] = False
    birthdayVisible: Optional[bool] = False
    workAnniversaryVisible: Optional[bool] = False
    mobileVisible: Optional[bool] = False
    emergencyContact: Optional[bool] = False
    bloodGroup: Optional[bool] = False
    employeePictureUpdatedWho: Optional[str] = None
    profilePictureApprovalMethod: Optional[str] = None
    displayFormatOption: Optional[str] = None
    strictPolicyEnforcement: Optional[bool] = False
    policyReviewFrequency: Optional[str] = None


class PolicyPost(PolicyBase):
    domain_id: str
    email: EmailStr


class PolicyResponse(PolicyBase):
    id: str
    domain_id: str
    email: EmailStr
    created_at: datetime
    updated_at: datetime