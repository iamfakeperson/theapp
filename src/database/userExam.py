import requests
import os
import sys
from dotenv import load_dotenv

# Add root directory to sys.path to allow absolute imports from src
root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, root_dir)

from src.utils.logger import Logger

logger = Logger()

# Load environment variables from .env file in the project's src directory
path = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
load_dotenv(os.path.join(path, ".env"))


def get_student_data(
    token: str, cookie: str = "tr_internal_toprankers_com=vqpj3i9ptp4otaepsqjphg9hf3"
):
    """
    Fetches student exam data from the internal TopRankers API based on the provided cURL command.

    Args:
        token (str): The JWT authentication token for the 'Token' header.
        cookie (str): The session cookie string for the 'Cookie' header.

    Returns:
        dict: The JSON response from the API, or None if an error occurs.
    """
    url = "https://internal.toprankers.com/api/v1/student_report/student_exams_user"
    params = {"fromAI": "True"}
    headers = {"Token": token, "Cookie": cookie}

    try:
        logger.log(
            f"Fetching student exams from internal API...",
            color="cyan",
            role="APIClient",
        )
        # A timeout is added as a best practice for network requests
        response = requests.get(url, headers=headers, params=params, timeout=30)
        response.raise_for_status()  # Raises an HTTPError for bad responses (4xx or 5xx)

        logger.log(
            f"Successfully fetched student exams. Status: {response.status_code}",
            color="green",
            role="APIClient",
        )
        return response.json()

    except requests.exceptions.HTTPError as http_err:
        logger.log(
            f"HTTP error occurred while fetching student exams: {http_err}",
            color="red",
            role="APIClient",
        )
        logger.log(f"Response content: {response.text}", color="red", role="APIClient")
    except requests.exceptions.ConnectionError as conn_err:
        logger.log(
            f"Connection error occurred while fetching student exams: {conn_err}",
            color="red",
            role="APIClient",
        )
    except requests.exceptions.Timeout as timeout_err:
        logger.log(
            f"Timeout error occurred while fetching student exams: {timeout_err}",
            color="red",
            role="APIClient",
        )
    except requests.exceptions.RequestException as req_err:
        logger.log(
            f"An unexpected error occurred while fetching student exams: {req_err}",
            color="red",
            role="APIClient",
        )

    return None
