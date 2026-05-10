# selfservice/resignation/utils.py

from bson import ObjectId


def resignation_to_dict(doc):
    doc["id"] = str(doc["_id"])
    del doc["_id"]
    return doc