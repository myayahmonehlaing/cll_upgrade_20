"""ZKT Attendance API Client Module."""

from enum import IntEnum
from logging import getLogger

import requests

from ..utils.config import ZKTConfig

_logger = getLogger(__name__)


def get_data(target_date, departments, size):
    """Fetches attendance data for a specific date from the ZKT API."""
    try:
        zkt_config = ZKTConfig()
        # Add Try catch
        return get_attendance_data(
            url=zkt_config.url,
            token=get_auth_token(
                url=zkt_config.url,
                username=zkt_config.config.get("USERNAME"),
                password=zkt_config.config.get("PASSWORD"),
            ),
            departments=departments,
            target_date=target_date,
            page_size=int(zkt_config.config.get("SIZE", size)),
        )

    except (ValueError, requests.HTTPError, requests.RequestException) as e:
        _logger.error("Error of : %s", e)
    return []


def get_auth_token(url: str, username: str, password: str) -> str:
    """
    Connects to the API to get an authentication token.

    Returns:
        str: The authentication token if successful, otherwise None.
    Raises:
        requests.RequestException: If the request fails.
        ValueError: If the response is invalid or token is missing.
    """
    response = requests.post(
        f"{url}/api-token-auth/",
        json={"username": username, "password": password},
        timeout=10,
    )
    response.raise_for_status()  # raises HTTPError if status != 200

    token = response.json().get("token")
    if not token:
        raise ValueError("Authentication succeeded but no token found in response.")
    return token


def get_attendance_data(
    url: str, token: str, departments: str, target_date: str, page_size: int
) -> list:
    """
    Fetches the first/last punch report from the API for a given date.

    Returns:
        list: A list of attendance records (dictionaries).
    Raises:
        requests.RequestException: If the request fails.
        ValueError: If the response is invalid.
    """
    params = {
        "start_date": target_date,
        "end_date": target_date,
        "departments": departments,
        "areas": -1,
        "groups": -1,
        "employees": -1,
        "page_size": page_size,
    }
    response = requests.get(
        f"{url}/att/api/firstLastReport/",
        headers={"Authorization": f"Token {token}"},
        params=params,
        timeout=30,
    )
    response.raise_for_status()

    data = response.json().get("data")
    if data is None:
        raise ValueError("Invalid response: 'data' key not found.")
    return data
