from fastapi import APIRouter, Depends, HTTPException, Path, status, utils
from bson import ObjectId
from typing import List
import logging
from datetime import datetime, timezone

from auth import get_current_user
from email_config.models import EmailConfigCreate, EmailConfigResponse  # ✅ Add timezone

from . import schemas, crypto, utils as email_utils
from .smtp import verify_smtp_and_send_test

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/{domain_id}/{admin_email}", response_model=schemas.EmailConfigResponse, status_code=201)
async def create_email_config(
    payload: schemas.EmailConfigCreate,
    domain_id: str = Path(...),
    admin_email: str = Path(...),
):
    coll = email_utils.get_email_config_collection()
    now = datetime.now(timezone.utc)  # ✅ Fixed

    enc_pwd = crypto.encrypt_password(payload.smtp_password)

    doc = {
        **payload.dict(exclude={"smtp_password"}),
        "smtp_password_enc": enc_pwd,
        "domain_id": domain_id,
        "admin_email": admin_email,
        "created_at": now,
        "updated_at": now,
    }

    # optional: prevent duplicate display_name per domain
    existing = await coll.find_one({
        "domain_id": domain_id,
        "display_name": payload.display_name
    })
    if existing:
        raise HTTPException(status_code=400, detail="Config with this display_name already exists")

    result = await coll.insert_one(doc)
    doc["id"] = str(result.inserted_id)
    return doc



@router.patch(
    "/{domain_id}/{admin_email}/{cfg_id}",
    response_model=schemas.EmailConfigResponse
)
async def patch_email_config(
    cfg_id: str = Path(...),
    domain_id: str = Path(...),
    admin_email: str = Path(...),
    payload: schemas.EmailConfigBase = None,
):
    if not ObjectId.is_valid(cfg_id):
        raise HTTPException(status_code=400, detail="Invalid config ID")

    coll = email_utils.get_email_config_collection()
    obj_id = ObjectId(cfg_id)

    existing = await coll.find_one({
        "_id": obj_id,
        "domain_id": domain_id,
        "admin_email": admin_email,
    })
    if not existing:
        raise HTTPException(status_code=404, detail="")

    update = {k: v for k, v in payload.dict(exclude_unset=True).items()}
    if not update:
        raise HTTPException(status_code=400, detail="No fields to update")

    update["updated_at"] = datetime.now(timezone.utc)  

    await coll.update_one({"_id": obj_id}, {"$set": update})

    updated = await coll.find_one({"_id": obj_id})
    updated["id"] = str(updated["_id"])
    del updated["_id"]
    return updated
@router.post("/{domain_id}/{admin_email}",
             response_model=EmailConfigResponse,
             status_code=status.HTTP_201_CREATED)
async def create_email_config(
    payload: EmailConfigCreate,                
    domain_id: str = Path(...),
    admin_email: str = Path(...),
    current_user: dict = Depends(get_current_user),
):
    coll = email_utils.get_email_config_collection()
    now = datetime.now(timezone.utc)


    enc_pwd = crypto.encrypt_password(payload.smtp_password)


    doc = {
        **payload.dict(exclude={"smtp_password"}),
        "smtp_password_enc": enc_pwd,
        "domain_id": domain_id,
        "admin_email": admin_email,
        "verification_status": False,
        "created_at": now,
        "updated_at": now,
    }


    existing = await coll.find_one({
        "domain_id": domain_id,
        "display_name": payload.display_name,
    })
    if existing:
        raise HTTPException(
            status_code=400,
            detail="Config with this display_name already exists"
        )

    result = await coll.insert_one(doc)
    created = await coll.find_one({"_id": result.inserted_id})


    created["id"] = str(created["_id"])
    del created["_id"]
    return created
# # -------------------------------------------------
# # VERIFY & SEND TEST EMAIL
# # -------------------------------------------------
# @router.post("/{domain_id}/{admin_email}/{cfg_id}/verify")
# async def verify_email_config(
#     cfg_id: str = Path(...),
#     domain_id: str = Path(...),
#     admin_email: str = Path(...),
#     test_to: str = None,
# ):
#     if not ObjectId.is_valid(cfg_id):
#         raise HTTPException(status_code=400, detail="Invalid config ID")

#     coll = email_utils.get_email_config_collection()
#     cfg = await coll.find_one({
#         "_id": ObjectId(cfg_id),
#         "domain_id": domain_id,
#         "admin_email": admin_email,
#     })
#     if not cfg:
#         raise HTTPException(status_code=404, detail="")

#     result = verify_smtp_and_send_test(
#         auth_type=cfg["auth_type"],
#         host=cfg["smtp_host"],
#         port=int(cfg["smtp_port"]),
#         username=cfg.get("smtp_username"),
#         encrypted_password=cfg.get("smtp_password_enc"),
#         test_to=test_to or cfg["email_from_address"],
#         from_address=cfg["email_from_address"],
#     )

#     if result["success"]:
#         await coll.update_one(
#             {"_id": ObjectId(cfg_id)},
#             {"$set": {"verification_status": True, "updated_at": datetime.now(timezone.utc)}}  # ✅ Fixed
#         )
#     else:
#         await coll.update_one(
#             {"_id": ObjectId(cfg_id)},
#             {"$set": {"verification_status": False, "updated_at": datetime.now(timezone.utc)}}  # ✅ Fixed
#         )

#     return result

# -------------------------------------------------
# GET ALL (for a domain + admin)
# -------------------------------------------------
@router.get("/", response_model=List[schemas.EmailConfigResponse])
async def list_email_configs(domain_id: str, admin_email: str):
    coll = email_utils.get_email_config_collection()
    cursor = coll.find({"domain_id": domain_id, "admin_email": admin_email})
    docs = await cursor.to_list(length=200)

    for d in docs:
        d["id"] = str(d["_id"])
        del d["_id"]
        # hide encrypted password
        d.pop("smtp_password_enc", None)

    return docs



@router.get("/{domain_id}/{admin_email}/{cfg_id}", response_model=schemas.EmailConfigResponse)
async def get_email_config(
    cfg_id: str = Path(...),
    domain_id: str = Path(...),
    admin_email: str = Path(...),
):
    if not ObjectId.is_valid(cfg_id):
        raise HTTPException(status_code=400, detail="Invalid config ID")

    coll = email_utils.get_email_config_collection()
    doc = await coll.find_one({
        "_id": ObjectId(cfg_id),
        "domain_id": domain_id,
        "admin_email": admin_email,
    })
    if not doc:
        raise HTTPException(status_code=404, detail="")

    doc["id"] = str(doc["_id"])
    del doc["_id"]
    doc.pop("smtp_password_enc", None)
    return doc



@router.post("/{domain_id}/{admin_email}/{cfg_id}/verify")
async def verify_email_config(
    cfg_id: str = Path(...),
    domain_id: str = Path(...),
    admin_email: str = Path(...),
    test_to: str = None,               
):
    if not ObjectId.is_valid(cfg_id):
        raise HTTPException(status_code=400, detail="Invalid config ID")

    coll = email_utils.get_email_config_collection()
    cfg = await coll.find_one({
        "_id": ObjectId(cfg_id),
        "domain_id": domain_id,
        "admin_email": admin_email,
    })
    if not cfg:
        raise HTTPException(status_code=404, detail="")

    result = verify_smtp_and_send_test(
        auth_type=cfg["auth_type"],
        host=cfg["smtp_host"],
        port=int(cfg["smtp_port"]),
        username=cfg.get("smtp_username"),
        encrypted_password=cfg.get("smtp_password_enc"),
        test_to=test_to or cfg["email_from_address"],
        from_address=cfg["email_from_address"],
    )

    if result["success"]:
        await coll.update_one(
            {"_id": ObjectId(cfg_id)},
            {"$set": {"verification_status": True, "updated_at": utils.datetime.utcnow()}}
        )
    else:
        await coll.update_one(
            {"_id": ObjectId(cfg_id)},
            {"$set": {"verification_status": False, "updated_at": utils.datetime.utcnow()}}
        )

    return result