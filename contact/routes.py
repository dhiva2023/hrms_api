from fastapi import APIRouter, HTTPException, status
from bson import ObjectId

from signup.utils import generate_country_codes
from .models import ContactBase, ContactDB
from .utils import get_contact_collection
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

router = APIRouter()
COUNTRY_CODES = generate_country_codes()

@router.get("/countries")
async def get_all_countries():
    """Return all countries with their phone codes"""
    return COUNTRY_CODES

@router.post("/", response_model=ContactDB, status_code=status.HTTP_201_CREATED)
async def create_contact(contact: ContactBase):
    """
    Create a new contact entry in MongoDB.
    """
    try:
        # Validate input using Pydantic
        contact_data = contact.dict(exclude_unset=True)
        collection = get_contact_collection()
        result = collection.insert_one(contact_data)
        new_contact = collection.find_one({"_id": result.inserted_id})
        if not new_contact:
            logger.error("Failed to retrieve created contact")
            raise HTTPException(status_code=500, detail="Failed to retrieve created contact")
        new_contact["_id"] = str(new_contact["_id"])
        logger.info(f"Created contact with ID: {new_contact['_id']}")
        return ContactDB(**new_contact)
    except Exception as e:
        logger.error(f"Error saving contact: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to save contact: {str(e)}")

@router.get("/", response_model=list[ContactDB])
async def get_all_contacts():
    """
    Retrieve all stored contacts, handling invalid phone numbers.
    """
    try:
        collection = get_contact_collection()
        contacts = list(collection.find())
        valid_contacts = []
        for contact in contacts:
            try:
                # Convert ObjectId to string
                contact["_id"] = str(contact["_id"])
                # Fix phone number if invalid
                if "phone" in contact and not contact["phone"].startswith("+"):
                    logger.warning(f"Fixing invalid phone number for contact {contact['_id']}: {contact['phone']}")
                    contact["phone"] = f"+1{contact['phone']}"  # Add default country code (e.g., +1)
                valid_contacts.append(ContactDB(**contact))
            except Exception as e:
                logger.error(f"Skipping contact {contact.get('_id')} due to validation error: {str(e)}")
                continue
        return valid_contacts
    except Exception as e:
        logger.error(f"Error fetching contacts: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch contacts: {str(e)}")

@router.get("/{contact_id}", response_model=ContactDB)
async def get_contact(contact_id: str):
    """
    Retrieve a single contact by its ObjectId.
    """
    try:
        if not ObjectId.is_valid(contact_id):
            raise HTTPException(status_code=400, detail="Invalid ObjectId")
        collection = get_contact_collection()
        contact = collection.find_one({"_id": ObjectId(contact_id)})
        if not contact:
            raise HTTPException(status_code=404, detail="Contact not found")
        # Convert ObjectId to string
        contact["_id"] = str(contact["_id"])
        # Fix phone number if invalid
        if "phone" in contact and not contact["phone"].startswith("+"):
            logger.warning(f"Fixing invalid phone number for contact {contact['_id']}: {contact['phone']}")
            contact["phone"] = f"+1{contact['phone']}"
        return ContactDB(**contact)
    except Exception as e:
        logger.error(f"Error fetching contact {contact_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch contact: {str(e)}")

@router.delete("/{contact_id}")
async def delete_contact(contact_id: str):
    """
    Delete a contact by its ObjectId.
    """
    try:
        if not ObjectId.is_valid(contact_id):
            raise HTTPException(status_code=400, detail="Invalid ObjectId")
        collection = get_contact_collection()
        result = collection.delete_one({"_id": ObjectId(contact_id)})
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Contact not found")
        logger.info(f"Deleted contact with ID: {contact_id}")
        return {"message": "Contact deleted successfully"}
    except Exception as e:
        logger.error(f"Error deleting contact {contact_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to delete contact: {str(e)}")