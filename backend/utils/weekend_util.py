import pandas as pd
from datetime import datetime
from typing import Union


def is_weekend(date: Union[str, datetime, pd.Timestamp]) -> bool:
    """
    Check if a given date falls on a weekend (Saturday or Sunday).
    
    Args:
        date: Date in string format (YYYY-MM-DD), datetime object, or pandas Timestamp
        
    Returns:
        bool: True if the date is Saturday or Sunday, False otherwise
    """
    if isinstance(date, str):
        date = pd.to_datetime(date)
    elif isinstance(date, datetime):
        date = pd.Timestamp(date)
    
    # weekday() returns 5 for Saturday and 6 for Sunday
    return date.weekday() in (5, 6)


def get_weekend_label(date: Union[str, datetime, pd.Timestamp]) -> str:
    """
    Get Chinese weekend label for a date.
    
    Args:
        date: Date in string format (YYYY-MM-DD), datetime object, or pandas Timestamp
        
    Returns:
        str: '是' if weekend, '否' if weekday
    """
    return '是' if is_weekend(date) else '否'
