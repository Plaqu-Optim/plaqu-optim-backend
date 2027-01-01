from datetime import datetime, timezone

from fastapi.testclient import TestClient
import pytest

from app.security import create_access_token
from app.storage.users import UserRecord, UserStore


@pytest.fixture(autouse=True)
def _isolated_auth_env(monkeypatch, tmp_path, request):
    monkeypatch.setenv("PLAQU_OPTIM_JWT_SECRET", "test-suite-jwt-secret-at-least-32-bytes!")
    monkeypatch.setenv("PLAQU_OPTIM_USERS_DB", str(tmp_path / "users.sqlite3"))

    # Les tests d'authentification réelle (comptes, jetons, historique privé)
    # ne doivent pas recevoir l'identité métier injectée ci-dessous.
    if request.path.name in ("test_auth_api.py", "test_auth_foundation.py", "test_run_ownership.py"):
        return

    # Pour les tests métier existants (B3–B8), injecter un vrai JWT Bearer de test
    # sans modifier ni affaiblir la chaîne de validation de production.
    test_user = UserRecord(
        id="test-user-id",
        email="test@hospital.fr",
        hashed_password="not-used-in-bearer-check",
        created_at=datetime.now(timezone.utc),
    )
    monkeypatch.setattr(UserStore, "get_by_id", lambda self, uid: test_user)

    original_request = TestClient.request

    def _authenticated_request(self, method, url, **kwargs):
        headers = dict(kwargs.pop("headers", None) or {})
        if not any(k.lower() == "authorization" for k in headers):
            headers["Authorization"] = f"Bearer {create_access_token(test_user.id)}"
        return original_request(self, method, url, headers=headers, **kwargs)

    monkeypatch.setattr(TestClient, "request", _authenticated_request)
