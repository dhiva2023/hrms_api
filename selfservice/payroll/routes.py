import io
from typing import List, Optional
from fastapi import APIRouter, Body, HTTPException, Form, Path, Response, UploadFile, File, Query, Depends
from datetime import datetime, timedelta
import json
import logging
from bson import ObjectId
import pandas as pd
import os
import aiofiles
from pymongo import DESCENDING, ASCENDING

from .models import (
    PayrollResponse, 
    PayrollListResponse, 
    PayrollSummaryResponse,
    TaxSummaryResponse,
    PayrollExportResponse,
    PayrollQueryResponse,
    PayrollQueryCreate,
    UserResponse
)
from .utils import (
    get_payroll_collection, 
    get_users_collection,
    get_payroll_queries_collection,
    verify_token
)

router = APIRouter(prefix="/payroll", tags=["Payroll"])
logger = logging.getLogger(__name__)

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

# ==================== USER INFO ENDPOINTS ====================

@router.get("/auth/me", response_model=UserResponse)
async def get_current_user(
    token: str = Depends(verify_token)
):
    """Get current user information"""
    try:
        collection = get_users_collection()
        
        # Extract user info from token
        user_email = token.get("email")
        domain_id = token.get("domain_id")
        
        if not user_email or not domain_id:
            raise HTTPException(status_code=401, detail="Invalid token")
        
        user = await collection.find_one({
            "email": user_email,
            "domain_id": domain_id,
            "is_active": True
        })
        
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        user["id"] = str(user["_id"])
        return user
        
    except Exception as e:
        logger.error(f"Error fetching user: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# ==================== PAYROLL ENDPOINTS ====================

@router.get("/selfservice/payroll", response_model=PayrollListResponse)
async def get_payroll_data(
    domain_id: str = Query(..., description="Domain ID"),
    email: str = Query(..., description="User email"),
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(10, ge=1, le=100, description="Items per page"),
    sort_by: str = Query("paymentDate", description="Sort field"),
    sort_order: str = Query("desc", description="Sort order (asc/desc)"),
    year: Optional[str] = Query(None, description="Filter by year"),
    month: Optional[str] = Query(None, description="Filter by month"),
    status: Optional[str] = Query(None, description="Filter by status"),
    search: Optional[str] = Query(None, description="Search query")
):
    """Get payroll data with pagination and filters"""
    try:
        collection = get_payroll_collection()
        
        # Build query
        query = {
            "domain_id": domain_id,
            "email": email
        }
        
        if year:
            query["year"] = int(year)
        
        if month and month != "All":
            query["month"] = int(month)
        
        if status and status != "All":
            query["status"] = status.lower()
        
        if search:
            query["$or"] = [
                {"month": {"$regex": search, "$options": "i"}},
                {"payslipNumber": {"$regex": search, "$options": "i"}}
            ]
        
        # Get total count
        total_count = await collection.count_documents(query)
        
        # Determine sort order
        sort_direction = DESCENDING if sort_order == "desc" else ASCENDING
        sort_field = sort_by
        
        # Calculate pagination
        skip = (page - 1) * limit
        
        # Fetch data
        cursor = collection.find(query)
        cursor = cursor.sort(sort_field, sort_direction).skip(skip).limit(limit)
        
        payslips = await cursor.to_list(length=limit)
        
        # Process IDs
        for item in payslips:
            item["id"] = str(item["_id"])
        
        # Calculate summary
        summary = await calculate_payroll_summary(collection, domain_id, email)
        
        # Calculate tax summary
        tax_summary = await calculate_tax_summary(collection, domain_id, email, year)
        
        return PayrollListResponse(
            payslips=payslips,
            totalCount=total_count,
            totalPages=(total_count + limit - 1) // limit,
            currentPage=page,
            summary=summary,
            taxSummary=tax_summary
        )
        
    except Exception as e:
        logger.error(f"Error fetching payroll data: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/selfservice/payroll/export")
async def export_payroll_data(
    domain_id: str = Query(..., description="Domain ID"),
    email: str = Query(..., description="User email"),
    year: str = Query(..., description="Year to export"),
    month: Optional[str] = Query(None, description="Filter by month"),
    status: Optional[str] = Query(None, description="Filter by status"),
    search: Optional[str] = Query(None, description="Search query"),
    sort_by: str = Query("paymentDate", description="Sort field"),
    sort_order: str = Query("desc", description="Sort order")
):
    """Export payroll data to CSV"""
    try:
        collection = get_payroll_collection()
        
        # Build query
        query = {
            "domain_id": domain_id,
            "email": email,
            "year": int(year)
        }
        
        if month and month != "All":
            query["month"] = int(month)
        
        if status and status != "All":
            query["status"] = status.lower()
        
        if search:
            query["$or"] = [
                {"month": {"$regex": search, "$options": "i"}},
                {"payslipNumber": {"$regex": search, "$options": "i"}}
            ]
        
        # Determine sort order
        sort_direction = DESCENDING if sort_order == "desc" else ASCENDING
        
        # Fetch all data
        cursor = collection.find(query).sort(sort_by, sort_direction)
        payslips = await cursor.to_list(length=None)
        
        # Convert to DataFrame
        data = []
        for p in payslips:
            data.append({
                "Month": p.get("month"),
                "Year": p.get("year"),
                "Payslip Number": p.get("payslipNumber"),
                "Gross Salary": p.get("grossSalary"),
                "Deductions": p.get("deductions"),
                "Net Salary": p.get("netSalary"),
                "Status": p.get("status"),
                "Payment Date": p.get("paymentDate"),
                "Basic Salary": p.get("basicSalary"),
                "Allowances": p.get("allowances"),
                "Taxes": p.get("taxes"),
                "Bonuses": p.get("bonuses")
            })
        
        df = pd.DataFrame(data)
        
        # Create CSV in memory
        output = io.StringIO()
        df.to_csv(output, index=False)
        output.seek(0)
        
        return Response(
            content=output.getvalue(),
            media_type="text/csv",
            headers={
                "Content-Disposition": f"attachment; filename=payroll_export_{year}.csv"
            }
        )
        
    except Exception as e:
        logger.error(f"Error exporting payroll data: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/selfservice/payroll/{payslip_id}", response_model=PayrollResponse)
async def get_payslip_by_id(
    domain_id: str = Query(..., description="Domain ID"),
    email: str = Query(..., description="User email"),
    payslip_id: str = Path(..., description="Payslip ID")
):
    """Get a specific payslip by ID"""
    try:
        collection = get_payroll_collection()
        
        try:
            obj_id = ObjectId(payslip_id)
        except:
            raise HTTPException(status_code=400, detail="Invalid payslip ID")
        
        payslip = await collection.find_one({
            "_id": obj_id,
            "domain_id": domain_id,
            "email": email
        })
        
        if not payslip:
            raise HTTPException(status_code=404, detail="Payslip not found")
        
        payslip["id"] = str(payslip["_id"])
        return payslip
        
    except Exception as e:
        logger.error(f"Error fetching payslip: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/selfservice/payroll/{payslip_id}/download")
async def download_payslip(
    domain_id: str = Query(..., description="Domain ID"),
    email: str = Query(..., description="User email"),
    payslip_id: str = Path(..., description="Payslip ID")
):
    """Generate download URL for payslip"""
    try:
        collection = get_payroll_collection()
        
        try:
            obj_id = ObjectId(payslip_id)
        except:
            raise HTTPException(status_code=400, detail="Invalid payslip ID")
        
        payslip = await collection.find_one({
            "_id": obj_id,
            "domain_id": domain_id,
            "email": email
        })
        
        if not payslip:
            raise HTTPException(status_code=404, detail="Payslip not found")
        
        # Generate download URL (this could be a signed URL to your file storage)
        download_url = f"/api/payroll/files/{payslip.get('payslipNumber')}.pdf"
        
        return {
            "success": True,
            "downloadUrl": download_url,
            "payslipNumber": payslip.get("payslipNumber")
        }
        
    except Exception as e:
        logger.error(f"Error generating download URL: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# ==================== PAYROLL QUERIES ENDPOINTS ====================

@router.post("/selfservice/payroll/queries", response_model=PayrollQueryResponse)
async def create_payroll_query(
    domain_id: str = Form(...),
    email: str = Form(...),
    query_data: str = Form(...),
    attachment: Optional[UploadFile] = File(None)
):
    """Create a new payroll query"""
    try:
        if not query_data.strip():
            raise HTTPException(status_code=400, detail="query_data is required")
        
        try:
            data = json.loads(query_data)
            if not isinstance(data, dict):
                raise ValueError("query_data must be a JSON object")
        except json.JSONDecodeError as e:
            raise HTTPException(status_code=400, detail=f"Invalid JSON: {str(e)}")
        
        collection = get_payroll_queries_collection()
        now = datetime.utcnow()
        
        # Handle attachment
        attachment_url = None
        if attachment and attachment.filename:
            # Define upload directory
            upload_dir = "uploads/payroll_queries"
            os.makedirs(upload_dir, exist_ok=True)
            
            # Generate unique filename
            timestamp = now.strftime("%Y%m%d_%H%M%S")
            file_extension = attachment.filename.rsplit(".", 1)[-1] if "." in attachment.filename else "bin"
            filename = f"{timestamp}_{domain_id}_{email}_query.{file_extension}"
            file_path = os.path.join(upload_dir, filename)
            
            # Save file
            async with aiofiles.open(file_path, 'wb') as out_file:
                content = await attachment.read()
                await out_file.write(content)
            
            attachment_url = f"/uploads/payroll_queries/{filename}"
        
        # Create query document
        query_doc = {
            "domain_id": domain_id,
            "email": email,
            "subject": data.get("subject"),
            "category": data.get("category"),
            "description": data.get("description"),
            "priority": data.get("priority", "medium"),
            "attachment": attachment_url,
            "status": "open",
            "created_at": now,
            "updated_at": now,
            "assigned_to": None,
            "responses": [],
            "is_active": True
        }
        
        # Validate required fields
        if not query_doc["subject"]:
            raise HTTPException(status_code=400, detail="Subject is required")
        if not query_doc["category"]:
            raise HTTPException(status_code=400, detail="Category is required")
        if not query_doc["description"]:
            raise HTTPException(status_code=400, detail="Description is required")
        
        result = await collection.insert_one(query_doc)
        inserted = await collection.find_one({"_id": result.inserted_id})
        inserted["id"] = str(inserted["_id"])
        
        logger.info(f"Created payroll query {inserted['id']} for {email}")
        
        return inserted
        
    except Exception as e:
        logger.error(f"Error creating payroll query: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/selfservice/payroll/queries", response_model=List[PayrollQueryResponse])
async def get_user_queries(
    domain_id: str = Query(...),
    email: str = Query(...),
    status: Optional[str] = Query(None)
):
    """Get all payroll queries for a user"""
    try:
        collection = get_payroll_queries_collection()
        
        query = {
            "domain_id": domain_id,
            "email": email,
            "is_active": True
        }
        
        if status:
            query["status"] = status
        
        cursor = collection.find(query).sort("created_at", DESCENDING)
        queries = await cursor.to_list(length=100)
        
        for q in queries:
            q["id"] = str(q["_id"])
        
        return queries
        
    except Exception as e:
        logger.error(f"Error fetching queries: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/selfservice/payroll/queries/{query_id}", response_model=PayrollQueryResponse)
async def get_query_by_id(
    domain_id: str = Query(...),
    email: str = Query(...),
    query_id: str = Path(...)
):
    """Get a specific query by ID"""
    try:
        collection = get_payroll_queries_collection()
        
        try:
            obj_id = ObjectId(query_id)
        except:
            raise HTTPException(status_code=400, detail="Invalid query ID")
        
        query = await collection.find_one({
            "_id": obj_id,
            "domain_id": domain_id,
            "email": email,
            "is_active": True
        })
        
        if not query:
            raise HTTPException(status_code=404, detail="Query not found")
        
        query["id"] = str(query["_id"])
        return query
        
    except Exception as e:
        logger.error(f"Error fetching query: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.patch("/selfservice/payroll/queries/{query_id}/status")
async def update_query_status(
    domain_id: str = Query(...),
    email: str = Query(...),
    query_id: str = Path(...),
    status_data: dict = Body(...)
):
    """Update query status"""
    try:
        collection = get_payroll_queries_collection()
        
        try:
            obj_id = ObjectId(query_id)
        except:
            raise HTTPException(status_code=400, detail="Invalid query ID")
        
        new_status = status_data.get("status")
        if not new_status:
            raise HTTPException(status_code=400, detail="Status is required")
        
        result = await collection.update_one(
            {
                "_id": obj_id,
                "domain_id": domain_id,
                "email": email
            },
            {
                "$set": {
                    "status": new_status,
                    "updated_at": datetime.utcnow()
                }
            }
        )
        
        if result.modified_count == 0:
            raise HTTPException(status_code=404, detail="Query not found or status unchanged")
        
        return {"success": True, "message": f"Query status updated to {new_status}"}
        
    except Exception as e:
        logger.error(f"Error updating query status: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# ==================== HELPER FUNCTIONS ====================

async def calculate_payroll_summary(collection, domain_id: str, email: str):
    """Calculate payroll summary statistics"""
    try:
        # Get all payslips for the user
        cursor = collection.find({
            "domain_id": domain_id,
            "email": email
        })
        
        payslips = await cursor.to_list(length=None)
        
        if not payslips:
            return PayrollSummaryResponse(
                totalGross=0,
                totalNet=0,
                totalDeductions=0,
                averageMonthlySalary=0,
                ytdBonus=0,
                ytdReimbursements=0,
                lastUpdated=datetime.utcnow().isoformat(),
                taxPaid=0,
                pendingPayslips=0
            )
        
        # Calculate totals
        total_gross = sum(p.get("grossSalary", 0) for p in payslips)
        total_net = sum(p.get("netSalary", 0) for p in payslips)
        total_deductions = sum(p.get("deductions", 0) for p in payslips)
        total_bonus = sum(p.get("bonuses", 0) for p in payslips)
        total_tax = sum(p.get("taxes", 0) for p in payslips)
        
        # Count pending payslips
        pending_count = sum(1 for p in payslips if p.get("status") == "pending")
        
        # Calculate average (assuming monthly payslips)
        avg_salary = total_net / len(payslips) if payslips else 0
        
        # Get current year's YTD
        current_year = datetime.utcnow().year
        ytd_payslips = [p for p in payslips if p.get("year") == current_year]
        ytd_bonus = sum(p.get("bonuses", 0) for p in ytd_payslips)
        
        return PayrollSummaryResponse(
            totalGross=total_gross,
            totalNet=total_net,
            totalDeductions=total_deductions,
            averageMonthlySalary=avg_salary,
            ytdBonus=ytd_bonus,
            ytdReimbursements=0,  # Add if you have reimbursements data
            lastUpdated=datetime.utcnow().isoformat(),
            taxPaid=total_tax,
            pendingPayslips=pending_count
        )
        
    except Exception as e:
        logger.error(f"Error calculating summary: {str(e)}")
        return None

async def calculate_tax_summary(collection, domain_id: str, email: str, year: Optional[str] = None):
    """Calculate tax summary for the user"""
    try:
        if not year:
            year = str(datetime.utcnow().year)
        
        # Get payslips for the year
        cursor = collection.find({
            "domain_id": domain_id,
            "email": email,
            "year": int(year)
        })
        
        payslips = await cursor.to_list(length=None)
        
        if not payslips:
            return TaxSummaryResponse(
                financialYear=f"{year}-{int(year)+1}",
                totalTaxableIncome=0,
                taxDeducted=0,
                taxRefund=0,
                taxLiability=0
            )
        
        # Calculate totals
        total_income = sum(p.get("grossSalary", 0) for p in payslips)
        total_tax = sum(p.get("taxes", 0) for p in payslips)
        
        # Simple tax calculation (you may want to implement actual tax rules)
        tax_liability = total_income * 0.1  # Assuming 10% tax rate
        tax_refund = max(0, total_tax - tax_liability)
        
        return TaxSummaryResponse(
            financialYear=f"{year}-{int(year)+1}",
            totalTaxableIncome=total_income,
            taxDeducted=total_tax,
            taxRefund=tax_refund,
            taxLiability=tax_liability,
            form16Url=f"/api/payroll/tax/form16/{email}/{year}"  # Generate actual URL
        )
        
    except Exception as e:
        logger.error(f"Error calculating tax summary: {str(e)}")
        return None