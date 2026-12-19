"""Band integration status.
Band AI desktop is a hackathon requirement that the team must install and run on their own machine.
No Band SDK calls are implemented here yet because the SDK's API has not been verified against docs.band.ai.
status() reports this honestly; do not claim Band collaboration works until this module is implemented and tested."""
from ..config import settings

def status() -> dict:
    return {
        "integrated": False,
        "api_key_configured": bool(settings.band_api_key),
        "detail": "Band SDK integration not implemented/verified yet. Band desktop must be run by the team separately.",
    }
