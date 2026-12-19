"""Real Hindsight integration (hindsight-client). Never returns fake results:
if Hindsight is not configured or fails, MemoryUnavailable is raised and callers surface it."""
import logging
from dataclasses import dataclass
from ..config import settings

log = logging.getLogger("errorhunt.memory")

class MemoryUnavailable(Exception):
    pass

@dataclass
class RecalledMemory:
    id: str
    text: str
    type: str | None
    tags: list[str]

class HindsightMemory:
    def __init__(self, client=None, bank_id: str | None = None):
        self.bank_id = bank_id or settings.hindsight_bank_id
        self._client = client
        self._bank_ready = False

    @property
    def configured(self) -> bool:
        return self._client is not None or bool(settings.hindsight_base_url)

    def _c(self):
        if self._client is None:
            if not settings.hindsight_base_url:
                raise MemoryUnavailable("HINDSIGHT_BASE_URL is not set")
            from hindsight_client import Hindsight
            self._client = Hindsight(base_url=settings.hindsight_base_url,
                                     api_key=settings.hindsight_api_key or None, timeout=60.0)
        return self._client

    def ensure_bank(self):
        if self._bank_ready:
            return
        try:
            self._c().create_bank(
                bank_id=self.bank_id, name="ErrorHunt incidents",
                mission="Remember engineer-verified incident root causes, fixes, failed approaches and outcomes "
                        "so future investigations can reuse them. Never treat unverified AI hypotheses as facts.")
            self._bank_ready = True
        except MemoryUnavailable:
            raise
        except Exception as e:  # create_bank may fail if the bank already exists; verified by recall/retain later
            log.warning("create_bank: %s", e)
            self._bank_ready = True

    def retain_verified(self, incident_id: int, service: str, severity: str, title: str, outcome: str,
                        root_cause: str, solution: str, failed: str, notes: str) -> dict:
        content = (
            f"Engineer-verified incident #{incident_id}: {title}\n"
            f"Service: {service}. Severity: {severity}. Outcome: {outcome}.\n"
            f"Confirmed root cause: {root_cause or 'not determined'}\n"
            f"Solution applied: {solution or 'none'}\n"
            f"Failed approaches: {failed or 'none recorded'}\n"
            f"Engineer notes: {notes or 'none'}")
        try:
            self.ensure_bank()
            r = self._c().retain(bank_id=self.bank_id, content=content, document_id=f"incident-{incident_id}",
                                 context="engineer-verified incident resolution",
                                 tags=["verified", f"service:{service}", f"outcome:{outcome}"],
                                 update_mode="replace")
            if not getattr(r, "success", False):
                raise MemoryUnavailable("Hindsight retain returned success=False")
            return {"success": True, "operation_id": getattr(r, "operation_id", None)}
        except MemoryUnavailable:
            raise
        except Exception as e:
            raise MemoryUnavailable(f"retain failed: {e}") from e

    def recall(self, query: str, max_tokens: int = 2048) -> list[RecalledMemory]:
        try:
            self.ensure_bank()
            res = self._c().recall(bank_id=self.bank_id, query=query, max_tokens=max_tokens, budget="mid")
            return [RecalledMemory(id=str(r.id), text=r.text, type=r.type, tags=r.tags or []) for r in res.results]
        except MemoryUnavailable:
            raise
        except Exception as e:
            raise MemoryUnavailable(f"recall failed: {e}") from e

    def reflect(self, query: str) -> dict:
        try:
            self.ensure_bank()
            r = self._c().reflect(bank_id=self.bank_id, query=query, budget="mid", include_facts=True)
            return {"text": r.text, "abstained": r.abstained}
        except MemoryUnavailable:
            raise
        except Exception as e:
            raise MemoryUnavailable(f"reflect failed: {e}") from e

memory = HindsightMemory()
