from fastapi.testclient import TestClient


def test_openapi_documents_versioned_routes_and_error_contract(api_client: TestClient) -> None:
    schema = api_client.get("/openapi.json").json()
    assert "/enem/questoes" in schema["paths"]
    assert "/enem/meta/filtros" in schema["paths"]
    assert (
        schema["paths"]["/enem/questoes"]["post"]["responses"]["422"]["content"][
            "application/json"
        ]["schema"]["$ref"]
        == "#/components/schemas/ErroResposta"
    )
    assert (
        schema["paths"]["/enem/questoes"]["post"]["requestBody"]["content"][
            "application/json"
        ]["schema"]["$ref"]
        == "#/components/schemas/ListaQuestoesEntrada"
    )
    assert "area_id" in schema["components"]["schemas"]["AssuntoFiltroResposta"]["required"]
