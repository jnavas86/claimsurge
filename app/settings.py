"""How the app runs: hosted with sign-in, or in local mode on your own machine without it."""

import os
from collections.abc import Mapping

from azure.identity import AzureDeveloperCliCredential, ManagedIdentityCredential

LOCAL_MODE_SETTING = "CLAIMSURGE_LOCAL_MODE"


def azure_credential(env: Mapping[str, str] = os.environ):
    """How the app signs in to Azure, without a key: the web app's own identity on App Service, and the
    `azd auth login` account on your own machine."""
    if env.get("WEBSITE_SITE_NAME"):
        return ManagedIdentityCredential()
    return AzureDeveloperCliCredential(tenant_id=env.get("AZURE_TENANT_ID", ""), process_timeout=60)


def local_mode(env: Mapping[str, str] = os.environ) -> bool:
    """True in local mode, which has no sign-in. Raises on the hosted copy, so it can't start that way."""
    local = env.get(LOCAL_MODE_SETTING, "").strip().lower() in {"1", "true"}
    # App Service sets WEBSITE_SITE_NAME on every web app it runs.
    if local and env.get("WEBSITE_SITE_NAME"):
        raise RuntimeError(
            "Local mode has no sign-in, so the hosted copy refuses to start in it. "
            f"Remove {LOCAL_MODE_SETTING} from the web app's settings."
        )
    return local
