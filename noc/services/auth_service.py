import logging
from functools import cache

import msal

from core.config import settings
from notifier_slack import send_to_slack
from services import user_service

logger = logging.getLogger("noc.auth")

AUTHORITY = f"https://login.microsoftonline.com/{settings.ms_tenant_id}"


class LoginError(Exception):
    pass


@cache
def get_msal_app():
    return msal.ConfidentialClientApplication(
        settings.ms_client_id,
        authority=AUTHORITY,
        client_credential=settings.ms_client_secret.get_secret_value(),
    )


def start_login(session):
    flow = get_msal_app().initiate_auth_code_flow(
        [],
        redirect_uri=settings.ms_redirect_uri,
        prompt="select_account",
    )
    session["auth_flow"] = flow
    return flow["auth_uri"]


def finish_login(session, query_params):
    flow = session.pop("auth_flow", None)
    if flow is None:
        raise LoginError("No sign-in was in progress.")

    try:
        result = get_msal_app().acquire_token_by_auth_code_flow(flow, query_params)
    except ValueError as error:
        logger.warning(f"Sign-in response did not match: {error}")
        raise LoginError("The sign-in response did not match.") from error

    if "error" in result:
        logger.warning(f"Microsoft refused the sign-in: {result.get('error_description')}")
        raise LoginError("Microsoft refused the sign-in.")

    claims = result["id_token_claims"]
    user = {
        "name": claims.get("name", ""),
        "email": claims.get("preferred_username", ""),
    }

    user_service.record_login(user["email"], user["name"])
    count = user_service.get_login_count(user["email"])
    send_to_slack(f":key: *{user['name']}* ({user['email']}) signed in to the NOC (login #{count})")
    logger.info(f"{user['email']} signed in")
    return user
