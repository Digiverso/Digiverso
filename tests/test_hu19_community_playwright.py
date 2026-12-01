"""Pruebas Playwright de seguimiento, feed e intereses (HU-19)."""

from __future__ import annotations

import html
import json
import uuid
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from fastapi.testclient import TestClient

from app.cache.community_feed import InMemoryCommunityFeedCache
from app.domain.auth import AccountStatus, Role
from app.repository.auth_repository import auth_repository
from app.repository.categories import SQLiteCategoryRepository
from app.repository.community import SQLiteCommunityRepository
from app.repository.products import SQLiteProductRepository
from app.services.community import CommunityService
from tests.conftest import CATEGORIES_URL, PRODUCTS_URL

COMMUNITY_URL = "/api/v1/community"
BUYER_HEADERS = {"X-Actor-Id": "usr_comprador", "X-Actor-Roles": "consumidor"}
PRODUCER_HEADERS = {"X-Actor-Id": "usr_001", "X-Actor-Roles": "productor"}


def _capture(page, filename: str, title: str, data: object) -> None:
    directory = (
        Path(__file__).resolve().parents[1] / "artifacts" / "evidence" / "hu19"
    )
    directory.mkdir(parents=True, exist_ok=True)
    safe_data = html.escape(json.dumps(data, ensure_ascii=False, indent=2))
    page.set_content(
        "<!doctype html><html lang='es'><meta charset='utf-8'>"
        "<title>HU-19 - evidencia Playwright</title>"
        "<style>body{font:16px Segoe UI,sans-serif;background:#f4f6fb;color:#17233c;"
        "margin:40px}main{max-width:950px;margin:auto;background:white;padding:28px;"
        "border-radius:12px;box-shadow:0 6px 24px #17233c22}h1{font-size:24px}"
        "pre{white-space:pre-wrap;background:#f4f6fb;padding:18px;border-radius:8px}"
        "</style><main><h1>"
        f"{html.escape(title)}</h1><pre>{safe_data}</pre></main></html>"
    )
    page.screenshot(path=str(directory / filename), full_page=True)


def _create_account(nombre: str) -> str:
    email = f"{uuid.uuid4().hex}@example.com"
    account = auth_repository.crear_cuenta(
        nombre,
        email,
        "hash",
        AccountStatus.ACTIVA,
        Role.PRODUCTOR,
        datetime.now(timezone.utc),
    )
    return account.id


def _create_category(client: TestClient) -> str:
    response = client.post(
        CATEGORIES_URL,
        json={"nombre": f"Categoria {uuid.uuid4().hex[:8]}"},
    )
    assert response.status_code == 201
    return response.json()["data"]["id"]


def _publish_product(
    client: TestClient,
    create_product: Callable[..., Any],
    category_id: str,
    *,
    name: str,
    headers: dict[str, str] = PRODUCER_HEADERS,
) -> str:
    created = create_product(
        headers=headers,
        categoria_id=category_id,
        nombre=name,
        descripcion=f"{name}: contenido digital de prueba.",
    )
    assert created.status_code == 201
    product_id = created.json()["data"]["id"]
    archived = client.patch(
        f"{PRODUCTS_URL}/{product_id}/archive", headers=headers
    )
    assert archived.status_code == 200
    published = client.patch(
        f"{PRODUCTS_URL}/{product_id}/reactivate", headers=headers
    )
    assert published.status_code == 200
    assert published.json()["data"]["estado"] == "publicado"
    return product_id


def _configure_community(client: TestClient, **changes: object) -> None:
    settings = replace(client.app.state.community_settings, **changes)
    client.app.state.community_settings = settings
    client.app.state.community_service = CommunityService(
        repository=SQLiteCommunityRepository(client.app.state.database),
        product_repository=SQLiteProductRepository(client.app.state.database),
        category_repository=SQLiteCategoryRepository(client.app.state.database),
        account_provider=auth_repository.obtener_cuenta_por_id,
        cache=client.app.state.community_feed_cache,
        settings=settings,
    )


def test_follow_unfollow_limite_y_usuarios_inexistentes(
    client: TestClient, playwright_api, page
):
    producer_id = _create_account("Productor Uno")
    endpoint = f"{COMMUNITY_URL}/users/{producer_id}/follow"
    followed = playwright_api.post(endpoint, headers=BUYER_HEADERS)
    duplicate = playwright_api.post(endpoint, headers=BUYER_HEADERS)
    self_follow = playwright_api.post(
        f"{COMMUNITY_URL}/users/usr_comprador/follow", headers=BUYER_HEADERS
    )
    missing = playwright_api.post(
        f"{COMMUNITY_URL}/users/usr_inexistente/follow", headers=BUYER_HEADERS
    )

    assert followed.status == 201
    assert followed.json()["data"]["totalSiguiendo"] == 1
    assert followed.json()["data"]["totalSeguidores"] == 1
    assert duplicate.status == 409
    assert duplicate.json()["data"]["codigo"] == "FOLLOW_DUPLICATE"
    assert self_follow.status == 400
    assert self_follow.json()["data"]["codigo"] == "FOLLOW_SELF"
    assert missing.status == 404
    assert missing.json()["data"]["codigo"] == "USER_NOT_FOUND"

    unfollowed = playwright_api.delete(endpoint, headers=BUYER_HEADERS)
    assert unfollowed.status == 200
    assert unfollowed.json()["data"]["eliminado"] is True
    assert unfollowed.json()["data"]["totalSiguiendo"] == 0
    assert unfollowed.json()["data"]["totalSeguidores"] == 0

    _configure_community(client, max_following=1)
    first = _create_account("Productor Dos")
    second = _create_account("Productor Tres")
    first_follow = playwright_api.post(
        f"{COMMUNITY_URL}/users/{first}/follow", headers=BUYER_HEADERS
    )
    over_limit = playwright_api.post(
        f"{COMMUNITY_URL}/users/{second}/follow", headers=BUYER_HEADERS
    )
    assert first_follow.status == 201
    assert over_limit.status == 409
    assert over_limit.json()["data"]["regla"] == "COMU-05"

    _capture(
        page,
        "HU19_seguimiento.png",
        "HU-19 · Seguimiento, contadores y límites",
        {
            "seguir": followed.json(),
            "duplicado": duplicate.json(),
            "autoSeguimiento": self_follow.json(),
            "usuarioInexistente": missing.json(),
            "dejarDeSeguir": unfollowed.json(),
            "limite": over_limit.json(),
        },
    )


def test_feed_solo_muestra_publicados_de_seguidos_y_refresca_cache(
    client: TestClient,
    create_product: Callable[..., Any],
    playwright_api,
    page,
):
    followed_id = _create_account("Productor Uno")
    other_id = _create_account("Productor Dos")
    category_id = _create_category(client)
    followed_product = _publish_product(
        client, create_product, category_id, name="Producto seguido"
    )
    other_product = _publish_product(
        client,
        create_product,
        category_id,
        name="Producto no seguido",
        headers={"X-Actor-Id": other_id, "X-Actor-Roles": "productor"},
    )
    draft = create_product(
        headers=PRODUCER_HEADERS,
        categoria_id=category_id,
        nombre="Borrador no publicado",
    )
    assert draft.status_code == 201
    assert playwright_api.post(
        f"{COMMUNITY_URL}/users/{followed_id}/follow", headers=BUYER_HEADERS
    ).status == 201

    url = f"{COMMUNITY_URL}/feed/following"
    feed = playwright_api.get(url, headers=BUYER_HEADERS)
    assert feed.status == 200
    data = feed.json()["data"]
    assert data["total"] == 1
    assert data["items"][0]["productId"] == followed_product
    assert {"productId", "nombre", "autor", "precio", "fecha"} <= set(
        data["items"][0]
    )

    next_page = playwright_api.get(
        f"{url}?pagina=2&tamanioPagina=1", headers=BUYER_HEADERS
    )
    assert next_page.status == 200
    assert next_page.json()["data"]["items"] == []
    invalid_page = playwright_api.get(
        f"{url}?pagina=1&tamanioPagina=101", headers=BUYER_HEADERS
    )
    assert invalid_page.status == 422
    assert invalid_page.json()["data"]["codigo"] == "COMMUNITY_QUERY_INVALID"

    new_product = _publish_product(
        client, create_product, category_id, name="Nuevo producto seguido"
    )
    refreshed = playwright_api.get(url, headers=BUYER_HEADERS)
    assert refreshed.json()["data"]["total"] == 2
    assert {item["productId"] for item in refreshed.json()["data"]["items"]} == {
        followed_product,
        new_product,
    }
    assert other_product not in {
        item["productId"] for item in refreshed.json()["data"]["items"]
    }

    _capture(
        page,
        "HU19_feed.png",
        "HU-19 · Feed paginado de productores seguidos",
        {"feed": refreshed.json(), "paginaSiguiente": next_page.json()},
    )


def test_intereses_validan_categorias_y_limite_comu_08(
    client: TestClient, playwright_api
):
    first = _create_category(client)
    second = _create_category(client)
    url = f"{COMMUNITY_URL}/me/interests"
    accepted = playwright_api.put(
        url,
        headers=BUYER_HEADERS,
        data={"categorias": [first, first, second]},
    )
    assert accepted.status == 200
    assert accepted.json()["data"]["categorias"] == [first, second]

    unknown = playwright_api.put(
        url,
        headers=BUYER_HEADERS,
        data={"categorias": ["cat_inexistente"]},
    )
    assert unknown.status == 400
    assert unknown.json()["data"]["codigo"] == "INTEREST_INVALID"

    _configure_community(client, max_interests=1)
    exceeded = playwright_api.put(
        url, headers=BUYER_HEADERS, data={"categorias": [first, second]}
    )
    assert exceeded.status == 409
    assert exceeded.json()["data"]["regla"] == "COMU-08"


def test_recomendaciones_excluyen_comprados_y_propios_y_aplican_limite(
    client: TestClient,
    create_product: Callable[..., Any],
    playwright_api,
    page,
):
    category_id = _create_category(client)
    other_category_id = _create_category(client)
    recommended = _publish_product(
        client, create_product, category_id, name="Producto recomendado"
    )
    purchased = _publish_product(
        client, create_product, other_category_id, name="Producto comprado"
    )
    own = _publish_product(
        client,
        create_product,
        category_id,
        name="Producto propio",
        headers={"X-Actor-Id": "usr_comprador", "X-Actor-Roles": "productor"},
    )
    SQLiteProductRepository(client.app.state.database).add_license(
        purchased, actor_id="usr_comprador"
    )
    assert playwright_api.put(
        f"{COMMUNITY_URL}/me/interests",
        headers=BUYER_HEADERS,
        data={"categorias": [category_id]},
    ).status == 200

    response = playwright_api.get(
        f"{COMMUNITY_URL}/feed/recommended", headers=BUYER_HEADERS
    )
    assert response.status == 200
    data = response.json()["data"]
    product_ids = [item["productId"] for item in data["items"]]
    assert recommended in product_ids
    assert purchased not in product_ids
    assert own not in product_ids
    assert all(item["puntuacion"] > 0 for item in data["items"])
    assert data["orden"] == "puntuacion_desc,fecha_desc,id_asc"

    _configure_community(client, max_recommendations=1)
    limited = playwright_api.get(
        f"{COMMUNITY_URL}/feed/recommended", headers=BUYER_HEADERS
    )
    assert limited.status == 200
    assert limited.json()["data"]["limite"] == 1
    assert limited.json()["data"]["total"] == 1

    _capture(
        page,
        "HU19_recomendaciones.png",
        "HU-19 · Recomendaciones sin productos propios ni comprados",
        {"recomendaciones": response.json(), "limitadas": limited.json()},
    )
