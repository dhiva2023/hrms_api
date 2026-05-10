# # selfservice/attendance/utils.py

# from datetime import datetime
# from bson import ObjectId


# # ======================================================
# # CONVERT MONGO DOC → FRONTEND RESPONSE
# # ======================================================
# def attendance_to_dict(doc: dict) -> dict:
#     """
#     Convert MongoDB attendance doc → frontend friendly format
#     """

#     if not doc:
#         return {}

#     # convert _id
#     doc["id"] = str(doc["_id"])
#     del doc["_id"]

#     # safe defaults (frontend expect this structure)
#     doc["date"] = doc.get("date")
#     doc["status"] = doc.get("status", "present")

#     doc["check_in"] = doc.get("check_in")
#     doc["check_out"] = doc.get("check_out")
#     doc["total_hours"] = doc.get("total_hours")

#     doc["notes"] = doc.get("notes")
#     doc["regularized"] = doc.get("regularized", False)

#     return doc


# # ======================================================
# # DATE FORMAT SAFE (OPTIONAL USE)
# # ======================================================
# def safe_iso(date_value):
#     """
#     Convert datetime → ISO string safely
#     """

#     if not date_value:
#         return None

#     if isinstance(date_value, datetime):
#         return date_value.isoformat()

#     return date_value


# # ======================================================
# # MONTH FROM DATE (OPTIONAL USE)
# # ======================================================
# def get_month_name(date_str: str) -> str:
#     """
#     Extract month name from date string
#     """

#     try:
#         dt = datetime.fromisoformat(date_str)
#         return dt.strftime("%B")
#     except:
#         return ""
    


from datetime import datetime
from bson import ObjectId
 
 
# ======================================================
# CONVERT MONGO DOC → FRONTEND RESPONSE
# ======================================================
def attendance_to_dict(doc: dict) -> dict:
    """
    Convert MongoDB attendance doc → frontend friendly format
    """
 
    if not doc:
        return {}
 
    # convert _id
    doc["id"] = str(doc["_id"])
    del doc["_id"]
 
    # safe defaults (frontend expect this structure)
    doc["date"] = doc.get("date")
    doc["status"] = doc.get("status", "present")
 
    doc["check_in"] = doc.get("check_in")
    doc["check_out"] = doc.get("check_out")
    doc["total_hours"] = doc.get("total_hours")
 
    doc["notes"] = doc.get("notes")
    doc["regularized"] = doc.get("regularized", False)
 
    return doc
 
 
# ======================================================
# DATE FORMAT SAFE (OPTIONAL USE)
# ======================================================
def safe_iso(date_value):
    """
    Convert datetime → ISO string safely
    """
 
    if not date_value:
        return None
 
    if isinstance(date_value, datetime):
        return date_value.isoformat()
 
    return date_value
 
# ======================================================
# MONTH FROM DATE (OPTIONAL USE)
# ======================================================
def get_month_name(date_str: str) -> str:
    """
    Extract month name from date string
    """
 
    try:
        dt = datetime.fromisoformat(date_str)
        return dt.strftime("%B")
    except:
        return ""
   