from httpx import AsyncClient


async def test_health_returns_exactly_status_ok(client: AsyncClient) -> None:
    response = await client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_health_rejects_other_methods(client: AsyncClient) -> None:
    response = await client.post("/api/health")

    assert response.status_code == 405


async def test_openapi_describes_the_health_response(client: AsyncClient) -> None:
    schema = (await client.get("/openapi.json")).json()

    health = schema["components"]["schemas"]["HealthResponse"]
    assert health["required"] == ["status"]
    assert health["properties"]["status"]["const"] == "ok"
