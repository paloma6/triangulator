"""Tests du client vers le PointSetManager (PLAN.md, section 5).

L'appel réseau (`urllib.request.urlopen`) est remplacé par un faux : aucun
vrai serveur n'est contacté.
"""

import io
import json
import urllib.error

import pytest

from tests.helpers import VALID_ID, pack_point_set
from triangulator.psm_client import (
    DEFAULT_BASE_URL,
    InvalidPointSetDataError,
    PointSetManagerBadRequestError,
    PointSetManagerClient,
    PointSetManagerError,
    PointSetManagerUnavailableError,
    PointSetNotFoundError,
)

BASE_URL = "http://psm.test:8000"
POINTS = [(0.0, 0.0), (1.0, 0.0), (0.5, 1.0)]


class FakeResponse:
    """Réponse HTTP minimale renvoyée par le faux `urlopen`."""

    def __init__(self, body: bytes, status: int = 200) -> None:
        """Crée une réponse avec le corps et le statut donnés."""
        self._body = body
        self.status = status
        self.headers = {"Content-Type": "application/octet-stream"}

    def read(self, *args) -> bytes:
        """Renvoie le corps de la réponse."""
        return self._body

    def getcode(self) -> int:
        """Renvoie le statut HTTP."""
        return self.status

    def __enter__(self):
        """Permet d'utiliser la réponse dans un `with`."""
        return self

    def __exit__(self, *exc_info) -> None:
        """Ne fait rien à la sortie du `with`."""


def http_error(code: int) -> urllib.error.HTTPError:
    """Construit l'erreur que lève `urlopen` pour un statut HTTP `code`."""
    body = json.dumps({"code": "ERR", "message": "erreur simulée"}).encode()
    return urllib.error.HTTPError(
        f"{BASE_URL}/pointset/x", code, "erreur", None, io.BytesIO(body)
    )


class FakeUrlopen:
    """Faux `urllib.request.urlopen` qui renvoie une réponse ou lève une erreur."""

    def __init__(self, result) -> None:
        """Enregistre `result` : une `FakeResponse` ou une exception à lever."""
        self.result = result
        self.calls: list[dict] = []

    def __call__(self, request, *args, **kwargs):
        """Enregistre l'appel puis renvoie la réponse ou lève l'erreur."""
        url = getattr(request, "full_url", request)
        timeout = kwargs.get("timeout", args[1] if len(args) > 1 else None)
        self.calls.append({"url": url, "timeout": timeout})
        if isinstance(self.result, BaseException):
            raise self.result
        return self.result


@pytest.fixture
def fake_urlopen(monkeypatch):
    """Installe un faux `urlopen` ; à configurer via `fake_urlopen.result`."""
    fake = FakeUrlopen(FakeResponse(pack_point_set(POINTS)))
    monkeypatch.setattr("urllib.request.urlopen", fake)
    return fake


@pytest.fixture
def psm():
    """Client du PointSetManager pointant vers une URL de test."""
    return PointSetManagerClient(BASE_URL, timeout=2.0)


# --- Configuration ---------------------------------------------------------


def test_base_url_trailing_slash_is_removed():
    """Le `/` final de l'URL de base est retiré."""
    assert PointSetManagerClient(BASE_URL + "/").base_url == BASE_URL


def test_timeout_is_stored():
    """Le timeout donné au constructeur est conservé."""
    assert PointSetManagerClient(BASE_URL, timeout=1.5).timeout == 1.5


def test_from_env_uses_environment_variable(monkeypatch):
    """L'URL du PointSetManager vient de `POINT_SET_MANAGER_URL`."""
    monkeypatch.setenv("POINT_SET_MANAGER_URL", "http://psm:9000/")
    assert PointSetManagerClient.from_env().base_url == "http://psm:9000"


def test_from_env_default(monkeypatch):
    """Sans variable d'environnement, l'URL par défaut est utilisée."""
    monkeypatch.delenv("POINT_SET_MANAGER_URL", raising=False)
    assert PointSetManagerClient.from_env().base_url == DEFAULT_BASE_URL


# --- Cas nominal -----------------------------------------------------------


def test_get_point_set_returns_decoded_points(psm, fake_urlopen):
    """Une réponse 200 valide est décodée en liste de points."""
    assert psm.get_point_set(VALID_ID) == POINTS


def test_get_point_set_calls_the_right_url(psm, fake_urlopen):
    """Le client appelle `GET {base_url}/pointset/{id}` une seule fois."""
    psm.get_point_set(VALID_ID)
    assert [call["url"] for call in fake_urlopen.calls] == [
        f"{BASE_URL}/pointset/{VALID_ID}"
    ]


def test_get_point_set_always_uses_a_timeout(psm, fake_urlopen):
    """Un timeout est toujours transmis (pas d'attente infinie)."""
    psm.get_point_set(VALID_ID)
    assert fake_urlopen.calls[0]["timeout"] == 2.0


# --- Cas d'erreur ----------------------------------------------------------


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        (http_error(404), PointSetNotFoundError),
        (http_error(400), PointSetManagerBadRequestError),
        (http_error(503), PointSetManagerUnavailableError),
        (http_error(500), PointSetManagerUnavailableError),
        (http_error(418), PointSetManagerUnavailableError),
        (
            urllib.error.URLError(ConnectionRefusedError()),
            PointSetManagerUnavailableError,
        ),
        (urllib.error.URLError("hôte inconnu"), PointSetManagerUnavailableError),
        (urllib.error.URLError(TimeoutError()), PointSetManagerUnavailableError),
        (TimeoutError(), PointSetManagerUnavailableError),
        (ConnectionResetError(), PointSetManagerUnavailableError),
        (FakeResponse(b"\x05\x00"), InvalidPointSetDataError),
        (FakeResponse(b""), InvalidPointSetDataError),
        (FakeResponse(pack_point_set(POINTS) + b"\x00"), InvalidPointSetDataError),
    ],
    ids=[
        "404",
        "400",
        "503",
        "500",
        "statut-inattendu",
        "connexion-refusee",
        "hote-inconnu",
        "timeout-urlerror",
        "timeout",
        "connexion-coupee",
        "binaire-tronque",
        "corps-vide",
        "octets-en-trop",
    ],
)
def test_errors_are_translated(psm, fake_urlopen, result, expected):
    """Chaque problème est traduit en une exception dédiée."""
    fake_urlopen.result = result
    with pytest.raises(expected):
        psm.get_point_set(VALID_ID)


@pytest.mark.parametrize(
    "error",
    [
        PointSetNotFoundError,
        PointSetManagerUnavailableError,
        PointSetManagerBadRequestError,
        InvalidPointSetDataError,
    ],
)
def test_all_errors_share_a_base_class(error):
    """Toutes les erreurs du client héritent de `PointSetManagerError`."""
    assert issubclass(error, PointSetManagerError)
