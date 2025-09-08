#!/usr/bin/env python3
"""
Job persistence system for forecasting jobs.
Handles saving and loading job data to/from JSON files.
"""

import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional
import threading
import os

logger = logging.getLogger(__name__)

class JobPersistenceManager:
    """Manages persistent storage of forecasting jobs using JSON files."""
    
    def __init__(self, storage_dir: str = "job_storage"):
        """
        Initialize the job persistence manager.
        
        Args:
            storage_dir: Directory to store job files
        """
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(exist_ok=True)
        self.jobs_file = self.storage_dir / "jobs.json"
        self.lock = threading.RLock()
        
        # Ensure the jobs file exists
        if not self.jobs_file.exists():
            self._save_jobs_to_file({})
    
    def _save_jobs_to_file(self, jobs: Dict[str, Dict]) -> None:
        """Save jobs dictionary to JSON file."""
        try:
            with self.lock:
                # Create a backup first
                if self.jobs_file.exists():
                    backup_file = self.jobs_file.with_suffix('.json.bak')
                    self.jobs_file.replace(backup_file)
                
                # Write new data
                with open(self.jobs_file, 'w', encoding='utf-8') as f:
                    json.dump(jobs, f, indent=2, ensure_ascii=False, default=str)
                    
        except Exception as e:
            logger.error(f"Failed to save jobs to file: {str(e)}")
            # Try to restore backup if write failed
            backup_file = self.jobs_file.with_suffix('.json.bak')
            if backup_file.exists() and not self.jobs_file.exists():
                backup_file.replace(self.jobs_file)
            raise
    
    def _load_jobs_from_file(self) -> Dict[str, Dict]:
        """Load jobs dictionary from JSON file."""
        try:
            with self.lock:
                if not self.jobs_file.exists():
                    return {}
                
                with open(self.jobs_file, 'r', encoding='utf-8') as f:
                    jobs = json.load(f)
                    return jobs if isinstance(jobs, dict) else {}
                    
        except (json.JSONDecodeError, FileNotFoundError) as e:
            logger.warning(f"Failed to load jobs from file: {str(e)}")
            # Try to restore from backup
            backup_file = self.jobs_file.with_suffix('.json.bak')
            if backup_file.exists():
                try:
                    with open(backup_file, 'r', encoding='utf-8') as f:
                        jobs = json.load(f)
                        logger.info("Restored jobs from backup file")
                        return jobs if isinstance(jobs, dict) else {}
                except Exception as backup_e:
                    logger.error(f"Failed to restore from backup: {str(backup_e)}")
            return {}
        except Exception as e:
            logger.error(f"Unexpected error loading jobs: {str(e)}")
            return {}
    
    def load_all_jobs(self) -> Dict[str, Dict]:
        """Load all jobs from persistent storage."""
        return self._load_jobs_from_file()
    
    def save_job(self, job_id: str, job_data: Dict[str, Any]) -> None:
        """
        Save or update a single job.
        
        Args:
            job_id: Unique job identifier
            job_data: Job data dictionary
        """
        try:
            jobs = self._load_jobs_from_file()
            jobs[job_id] = job_data
            self._save_jobs_to_file(jobs)
            logger.debug(f"Saved job {job_id}")
        except Exception as e:
            logger.error(f"Failed to save job {job_id}: {str(e)}")
            raise
    
    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a specific job by ID.
        
        Args:
            job_id: Job identifier
            
        Returns:
            Job data dictionary or None if not found
        """
        try:
            jobs = self._load_jobs_from_file()
            return jobs.get(job_id)
        except Exception as e:
            logger.error(f"Failed to get job {job_id}: {str(e)}")
            return None
    
    def delete_job(self, job_id: str) -> bool:
        """
        Delete a job from persistent storage.
        
        Args:
            job_id: Job identifier
            
        Returns:
            True if job was deleted, False if not found
        """
        try:
            jobs = self._load_jobs_from_file()
            if job_id in jobs:
                del jobs[job_id]
                self._save_jobs_to_file(jobs)
                logger.debug(f"Deleted job {job_id}")
                return True
            return False
        except Exception as e:
            logger.error(f"Failed to delete job {job_id}: {str(e)}")
            return False
    
    def update_job_status(self, job_id: str, status: str, **kwargs) -> None:
        """
        Update job status and optional additional fields.
        
        Args:
            job_id: Job identifier
            status: New status
            **kwargs: Additional fields to update
        """
        try:
            jobs = self._load_jobs_from_file()
            if job_id in jobs:
                jobs[job_id]["status"] = status
                
                # Update timestamp based on status
                current_time = datetime.now().isoformat()
                if status == "running" and "started_at" not in jobs[job_id]:
                    jobs[job_id]["started_at"] = current_time
                elif status in ["completed", "failed"]:
                    jobs[job_id]["completed_at"] = current_time
                
                # Update any additional fields
                for key, value in kwargs.items():
                    jobs[job_id][key] = value
                
                self._save_jobs_to_file(jobs)
                logger.debug(f"Updated job {job_id} status to {status}")
            else:
                logger.warning(f"Job {job_id} not found for status update")
        except Exception as e:
            logger.error(f"Failed to update job {job_id} status: {str(e)}")
            raise
    
    def list_jobs(self, status_filter: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        List all jobs, optionally filtered by status.
        
        Args:
            status_filter: Optional status to filter by
            
        Returns:
            List of job dictionaries
        """
        try:
            jobs = self._load_jobs_from_file()
            job_list = list(jobs.values())
            
            if status_filter:
                job_list = [job for job in job_list if job.get("status") == status_filter]
            
            # Sort by created_at timestamp (newest first)
            job_list.sort(key=lambda x: x.get("created_at", ""), reverse=True)
            return job_list
        except Exception as e:
            logger.error(f"Failed to list jobs: {str(e)}")
            return []
    
    def cleanup_old_jobs(self, days_to_keep: int = 30) -> int:
        """
        Clean up jobs older than specified days.
        
        Args:
            days_to_keep: Number of days to keep jobs
            
        Returns:
            Number of jobs deleted
        """
        try:
            from datetime import timedelta
            
            jobs = self._load_jobs_from_file()
            current_time = datetime.now()
            cutoff_time = current_time - timedelta(days=days_to_keep)
            
            jobs_to_delete = []
            for job_id, job_data in jobs.items():
                try:
                    created_at = datetime.fromisoformat(job_data.get("created_at", ""))
                    if created_at < cutoff_time:
                        jobs_to_delete.append(job_id)
                except (ValueError, TypeError):
                    # If we can't parse the date, keep the job
                    continue
            
            for job_id in jobs_to_delete:
                del jobs[job_id]
            
            if jobs_to_delete:
                self._save_jobs_to_file(jobs)
                logger.info(f"Cleaned up {len(jobs_to_delete)} old jobs")
            
            return len(jobs_to_delete)
        except Exception as e:
            logger.error(f"Failed to cleanup old jobs: {str(e)}")
            return 0
    
    def get_storage_info(self) -> Dict[str, Any]:
        """Get information about the storage system."""
        try:
            jobs = self._load_jobs_from_file()
            total_jobs = len(jobs)
            
            # Count jobs by status
            status_counts = {}
            for job in jobs.values():
                status = job.get("status", "unknown")
                status_counts[status] = status_counts.get(status, 0) + 1
            
            # Get file size
            file_size = self.jobs_file.stat().st_size if self.jobs_file.exists() else 0
            
            return {
                "storage_dir": str(self.storage_dir),
                "jobs_file": str(self.jobs_file),
                "total_jobs": total_jobs,
                "status_counts": status_counts,
                "file_size_bytes": file_size,
                "last_modified": datetime.fromtimestamp(
                    self.jobs_file.stat().st_mtime
                ).isoformat() if self.jobs_file.exists() else None
            }
        except Exception as e:
            logger.error(f"Failed to get storage info: {str(e)}")
            return {"error": str(e)}


# Global instance
_job_persistence_manager = None

def get_job_persistence_manager() -> JobPersistenceManager:
    """Get the global job persistence manager instance."""
    global _job_persistence_manager
    if _job_persistence_manager is None:
        _job_persistence_manager = JobPersistenceManager()
    return _job_persistence_manager