"""
Automatic Cleanup System for Unverified Signups (TEST VERSION - 2 hours)
This module handles:
1. Scheduled background cleanup task
2. Manual cleanup endpoint
3. Automatic cleanup on app startup
"""

from datetime import datetime, timedelta
from typing import Dict, List
from fastapi import BackgroundTasks, HTTPException
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

# ============================================================================
# CONFIGURATION - Easy to change
# ============================================================================

# TESTING: Set to 2 minutes for easy testing
# PRODUCTION: Change to days=1 for 24 hours
EXPIRY_MINUTES = 1440  # Change this value as needed
SCHEDULE_MINUTES = 1  # Run cleanup every 1 minute for testing

# ============================================================================
# CLEANUP FUNCTION - Core Logic
# ============================================================================

async def cleanup_unverified_signups() -> Dict:
    """
    Delete signups that are:
    1. Not verified (email_verified = False)
    2. Older than EXPIRY_MINUTES minutes
    
    Returns statistics about the cleanup operation
    """
    try:
        from signup.utils import trial_collection
        coll = trial_collection()
        
        # Calculate cutoff time (EXPIRY_MINUTES minutes ago)
        cutoff_time = datetime.utcnow() - timedelta(minutes=EXPIRY_MINUTES)
        print(f"🧹 [TEST] Starting cleanup - Cutoff time: {cutoff_time}")
        print(f"📊 [TEST] Deleting signups older than {EXPIRY_MINUTES} minutes")
        
        # Find all unverified signups older than EXPIRY_MINUTES minutes
        query = {
            "email_verified": False,
            "created_at": {"$lt": cutoff_time}
        }
        
        # Get list of emails to be deleted (for logging)
        signups_to_delete = await coll.find(query).to_list(None)
        emails_to_delete = [signup.get("email") for signup in signups_to_delete]
        
        if not signups_to_delete:
            print(f"✅ No unverified signups older than {EXPIRY_MINUTES} minutes found")
            return {
                "status": "success",
                "deleted_count": 0,
                "message": f"No expired signups to clean up (older than {EXPIRY_MINUTES} minutes)"
            }
        
        # Delete the expired signups
        delete_result = await coll.delete_many(query)
        
        print(f"✅ Cleanup complete - Deleted {delete_result.deleted_count} signups")
        print(f"📧 Deleted emails: {', '.join(emails_to_delete)}")
        
        return {
            "status": "success",
            "deleted_count": delete_result.deleted_count,
            "deleted_emails": emails_to_delete,
            "cutoff_time": cutoff_time.isoformat(),
            "expiry_minutes": EXPIRY_MINUTES,
            "message": f"Successfully deleted {delete_result.deleted_count} expired unverified signups (older than {EXPIRY_MINUTES} minutes)"
        }
        
    except Exception as e:
        print(f"❌ Cleanup error: {str(e)}")
        import traceback
        traceback.print_exc()
        return {
            "status": "error",
            "deleted_count": 0,
            "error": str(e)
        }

# ============================================================================
# SCHEDULED CLEANUP - Runs automatically every minute (for testing)
# ============================================================================

# Global scheduler instance
scheduler = AsyncIOScheduler()

def start_cleanup_scheduler():
    """
    Start the automatic cleanup scheduler
    Runs every minute for testing
    """
    try:
        # For testing: Run every minute
        # For production: Use CronTrigger(minute=0) for hourly
        scheduler.add_job(
            cleanup_unverified_signups,
            trigger=IntervalTrigger(minutes=SCHEDULE_MINUTES),  # Run every minute
            id='cleanup_unverified_signups',
            name='Cleanup expired unverified signups',
            replace_existing=True,
            next_run_time=datetime.utcnow()  # Start immediately
        )
        scheduler.start()
        print(f"✅ [TEST] Cleanup scheduler started - runs every {SCHEDULE_MINUTES} minute(s)")
        print(f"⏰ [TEST] Will delete unverified signups older than {EXPIRY_MINUTES} minutes")
    except Exception as e:
        print(f"❌ Failed to start cleanup scheduler: {e}")

def stop_cleanup_scheduler():
    """Stop the cleanup scheduler"""
    try:
        scheduler.shutdown()
        print("✅ Cleanup scheduler stopped")
    except Exception as e:
        print(f"⚠️ Error stopping scheduler: {e}")

# ============================================================================
# CLEANUP STATISTICS FUNCTION
# ============================================================================

async def get_cleanup_stats():
    """
    Get statistics about unverified signups that would be cleaned up
    Does NOT delete anything - just reports
    """
    try:
        from signup.utils import trial_collection
        coll = trial_collection()
        
        cutoff_time = datetime.utcnow() - timedelta(minutes=EXPIRY_MINUTES)
        
        # Count total unverified signups
        total_unverified = await coll.count_documents({"email_verified": False})
        
        # Count expired unverified signups
        expired_unverified = await coll.count_documents({
            "email_verified": False,
            "created_at": {"$lt": cutoff_time}
        })
        
        # Get sample of expired signups
        expired_samples = await coll.find(
            {
                "email_verified": False,
                "created_at": {"$lt": cutoff_time}
            },
            {"email": 1, "created_at": 1, "domain": 1}
        ).limit(10).to_list(10)
        
        # Calculate ages in minutes
        now = datetime.utcnow()
        aged_samples = []
        for s in expired_samples:
            created_at = s.get("created_at")
            if created_at:
                age_seconds = (now - created_at).total_seconds()
                age_minutes = round(age_seconds / 60, 1)
            else:
                age_minutes = None
                
            aged_samples.append({
                "email": s.get("email"),
                "domain": s.get("domain"),
                "created_at": created_at.isoformat() if created_at else None,
                "age_minutes": age_minutes
            })
        
        return {
            "status": "success",
            "test_mode": True,
            "expiry_minutes": EXPIRY_MINUTES,
            "schedule_minutes": SCHEDULE_MINUTES,
            "cutoff_time": cutoff_time.isoformat(),
            "total_unverified": total_unverified,
            "expired_unverified": expired_unverified,
            "sample_expired_signups": aged_samples,
            "note": f"TEST MODE: Deleting unverified signups older than {EXPIRY_MINUTES} minutes"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ============================================================================
# CREATE TEST SIGNUP FUNCTION (For Testing)
# ============================================================================

async def create_test_signup(email: str = None):
    """
    Create a test signup for cleanup testing
    """
    try:
        from signup.utils import trial_collection
        coll = trial_collection()
        
        # Create a test email if not provided
        if not email:
            timestamp = datetime.utcnow().strftime("%H%M%S")
            email = f"test-{timestamp}@example.com"
        
        # Create a signup with current time minus 5 minutes (to be immediately eligible for cleanup)
        test_signup = {
            "email": email,
            "email_verified": False,
            "created_at": datetime.utcnow() - timedelta(minutes=5),  # Already 5 minutes old
            "firstName": "Test",
            "lastName": "User",
            "domain": "test.com",
            "company": "Test Company",
            "country": "Test Country",
            "phone": "1234567890",
            "password": "hashed_password",
            "is_active": True,
            "warning_sent": False,
            "test_signup": True  # Mark as test for easy identification
        }
        
        result = await coll.insert_one(test_signup)
        
        print(f"✅ Created test signup: {email}")
        print(f"📝 Created 5 minutes ago (eligible for immediate cleanup)")
        
        return {
            "status": "success",
            "email": email,
            "inserted_id": str(result.inserted_id),
            "created_at": test_signup["created_at"].isoformat(),
            "message": f"Test signup created and will be cleaned up in {EXPIRY_MINUTES} minutes"
        }
        
    except Exception as e:
        print(f"❌ Failed to create test signup: {e}")
        return {"status": "error", "error": str(e)}

# ============================================================================
# TEST UTILITY FUNCTIONS
# ============================================================================

async def run_test_cleanup_cycle():
    """
    Run a complete test cycle:
    1. Create test signup
    2. Show stats
    3. Run cleanup
    4. Show final stats
    """
    print("\n" + "="*60)
    print("🧪 RUNNING COMPLETE TEST CYCLE")
    print("="*60)
    
    # Step 1: Create test signup
    print("\n1️⃣ Creating test signup...")
    test_result = await create_test_signup()
    
    # Step 2: Show initial stats
    print("\n2️⃣ Checking cleanup stats...")
    stats = await get_cleanup_stats()
    print(f"   Unverified signups: {stats['total_unverified']}")
    print(f"   Eligible for cleanup: {stats['expired_unverified']}")
    
    # Step 3: Run cleanup
    print("\n3️⃣ Running cleanup...")
    cleanup_result = await cleanup_unverified_signups()
    print(f"   Deleted: {cleanup_result.get('deleted_count', 0)}")
    
    # Step 4: Show final stats
    print("\n4️⃣ Final stats...")
    final_stats = await get_cleanup_stats()
    print(f"   Remaining unverified: {final_stats['total_unverified']}")
    
    print("\n✅ Test cycle complete!")
    return {
        "test_signup": test_result,
        "initial_stats": stats,
        "cleanup_result": cleanup_result,
        "final_stats": final_stats
    }