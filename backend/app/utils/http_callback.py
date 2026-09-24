import logging

import requests

from app.config import settings

logger = logging.getLogger(__name__)


def send_callback(job_number: str, callback_url: str, data: list):
    """Post a result to one of the API's callback endpoints.

    The callback endpoints accept a post only when it carries the shared
    callback token, so that results can come only from the platform's own
    subscribers and not from anything else that can reach the API.

    :param job_number: The job number the result belongs to
    :param callback_url: The callback endpoint to post to
    :param data: The result, as a list of records
    :return: The endpoint's JSON response, or None if the post failed
    """
    full_callback_url = f"{callback_url}?job_number={job_number}"
    headers = {"X-Callback-Token": settings.callback_token}
    try:
        response = requests.post(
            full_callback_url, json=data, headers=headers, timeout=30
        )
        response.raise_for_status()
        logger.info(
            "Callback for job %s delivered with status %s",
            job_number,
            response.status_code,
        )
        return response.json()
    except requests.exceptions.RequestException as e:
        logger.error("Callback for job %s failed: %s", job_number, e)
        return None
