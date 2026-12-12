"""Client HTTP vers le PointSetManager.

Les appels réseau passent par `urllib.request.urlopen` (bibliothèque
standard), avec un timeout systématique. Toutes les erreurs sont traduites en
sous-classes de `PointSetManagerError`.
"""

import http.client
import os
import urllib.error
import urllib.request

from triangulator.binary import InvalidPointSetError, Point, decode_point_set

DEFAULT_BASE_URL = "http://localhost:8000"
"""URL du PointSetManager si `POINT_SET_MANAGER_URL` n'est pas définie."""

DEFAULT_TIMEOUT = 5.0
"""Timeout par défaut des appels au PointSetManager, en secondes."""


class PointSetManagerError(Exception):
    """Erreur générique lors d'un échange avec le PointSetManager."""


class PointSetNotFoundError(PointSetManagerError):
    """Le PointSetManager ne connaît pas le `PointSetID` demandé (404)."""


class PointSetManagerUnavailableError(PointSetManagerError):
    """Le PointSetManager est injoignable, trop lent ou en erreur."""


class PointSetManagerBadRequestError(PointSetManagerError):
    """Le PointSetManager a refusé la requête (400)."""


class InvalidPointSetDataError(PointSetManagerError):
    """Le PointSetManager a renvoyé un `PointSet` binaire invalide."""


class PointSetManagerClient:
    """Récupère des `PointSet` auprès du PointSetManager."""

    def __init__(self, base_url: str, timeout: float = DEFAULT_TIMEOUT) -> None:
        """Crée un client pour le PointSetManager situé à `base_url`.

        Le `/` final éventuel de `base_url` est retiré.
        """
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    @classmethod
    def from_env(cls) -> "PointSetManagerClient":
        """Crée un client à partir de la variable `POINT_SET_MANAGER_URL`."""
        return cls(os.environ.get("POINT_SET_MANAGER_URL", DEFAULT_BASE_URL))

    def get_point_set(self, point_set_id: str) -> list[Point]:
        """Récupère et décode le `PointSet` d'identifiant `point_set_id`.

        Appelle `GET {base_url}/pointset/{point_set_id}`. Lève
        `PointSetNotFoundError` (404), `PointSetManagerBadRequestError` (400),
        `PointSetManagerUnavailableError` (autre code d'erreur, problème
        réseau ou timeout) ou `InvalidPointSetDataError` (binaire invalide).
        """
        url = f"{self.base_url}/pointset/{point_set_id}"
        try:
            with urllib.request.urlopen(url, timeout=self.timeout) as response:
                body = response.read()
        except urllib.error.HTTPError as error:
            if error.code == 404:
                raise PointSetNotFoundError(
                    f"PointSet {point_set_id} inconnu"
                ) from error
            if error.code == 400:
                raise PointSetManagerBadRequestError(
                    f"requête refusée par le PointSetManager : {url}"
                ) from error
            raise PointSetManagerUnavailableError(
                f"le PointSetManager a répondu {error.code}"
            ) from error
        except (OSError, http.client.HTTPException) as error:
            # URLError, TimeoutError, ConnectionError... sont des OSError.
            raise PointSetManagerUnavailableError(
                f"PointSetManager injoignable : {error}"
            ) from error
        try:
            return decode_point_set(body)
        except InvalidPointSetError as error:
            raise InvalidPointSetDataError(
                f"PointSet invalide reçu du PointSetManager : {error}"
            ) from error
