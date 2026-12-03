import math
from datetime import datetime

DEFAULT_EMPTYSTRING =''

from datetime import datetime

@staticmethod
def parse_date(date_str: str, formats: list = None) -> datetime:
    """Parses a date string into a datetime object from a list of possible formats.
    
    Args:
        date_str (str): The date string to parse.
        formats (list): A list of date formats to try.

    Returns:
        datetime: A datetime object if parsing is successful, or None if parsing fails.
    """
    if formats is None:
        # Extended list of formats to try
        formats = [
            '%b %d, %Y',        # Aug 01, 2024
            '%d-%b-%y',         # 01-Aug-24
            '%d-%b-%Y',         # 01-Aug-2024
            '%m/%d/%y',         # 08/01/24
            '%d/%m/%y',         # 01/08/24
            '%m/%d/%Y',         # 08/01/2024
            '%d/%m/%Y',         # 01/08/2024
            '%Y-%m-%d',         # 2024-08-01
            '%Y%m%d',           # 20240801
            '%m-%d-%y',         # 08-01-24
            '%m-%d-%Y',         # 08-01-2024
            '%d-%m-%y',         # 01-08-24
            '%d-%m-%Y',         # 01-08-2024
            '%B %d, %Y',        # August 01, 2024
            '%d %B %Y',         # 01 August 2024
            '%d %b %Y',         # 01 Aug 2024
            '%Y-%m-%dT%H:%M:%S',  # 2024-08-01T14:30:00
            '%Y-%m-%dT%H:%M:%S.%fZ', # 2024-08-01T14:30:00.123Z
            '%d-%m-%Y %H:%M:%S', # 01-08-2024 14:30:00
            '%m/%d/%Y %H:%M:%S', # 08/01/2024 14:30:00
            '%Y-%m-%d %H:%M:%S', # 2024-08-01 14:30:00
            '%d-%b-%Y %H:%M:%S', # 01-Aug-2024 14:30:00
            '%b-%y',             # Aug-24
            '%d-%b',             # 01-Aug
            '%b-%d',             # Aug-01
        ]
    
    for date_format in formats:
        try:
            return datetime.strptime(date_str, date_format)
        except ValueError:
            continue  # Try the next format
    
    print(f"Failed to parse date: {date_str}")
    return None

@staticmethod
def handle_nan(value, default: str = "") -> str:
    """Checks for NaN values and replaces them with a default value.
    
    Args:
        value: The value to check.
        default (str): The default value to return if `value` is NaN.

    Returns:
        str: The original value if it's not NaN, otherwise the default value.
    """
    if isinstance(value, float) and math.isnan(value):
        return default
    return value

@staticmethod
def replace_value(data_value):
    if isinstance(data_value, str):
        data_split = data_value.split('--')
        if not len(data_split) <= 1:
            return data_value.replace('--', DEFAULT_EMPTYSTRING)
    return data_value

@staticmethod
def convert_int(value):
    if value and isinstance(value, float):
        return int(value).__str__()
    return value
