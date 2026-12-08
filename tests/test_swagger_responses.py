"""Regression tests for the document Swagger UI actually loads."""

from specsnap.api import responses as docs
from tests.conftest import PNG, MakeEnv


async def test_swagger_response_contracts(make_env: MakeEnv) -> None:
    env = await make_env(run_worker=False)
    assert "/v1/openapi.json" in (await env.client.get("/docs")).text
    spec = (await env.client.get("/v1/openapi.json")).json()
    paths = spec["paths"]
    for path, methods in paths.items():
        for operation in methods.values():
            responses = operation["responses"]
            assert "422" not in responses
            for code, response in responses.items():
                if code == "200" and "/artifacts/" in path:
                    assert set(response["content"]) == {
                        "image/jpeg",
                        "image/png",
                        "image/webp",
                        "image/heic",
                    }
                    assert all(
                        media["schema"]["format"] == "binary"
                        for media in response["content"].values()
                    )
                    continue
                schema = response["content"]["application/json"]["schema"]
                model = schema["$ref"].split("/")[-1]
                assert spec["components"]["schemas"][model]["properties"]
                media = response["content"]["application/json"]
                if "example" in media:
                    sample = media["example"]
                    validated = getattr(docs, model).model_validate(sample)
                    assert (
                        validated.model_dump(mode="json", by_alias=True, exclude_unset=True)
                        == sample
                    )
                if int(code) >= 400:
                    assert model == "ErrorResponse"

    base = "/v1/extractions"
    key = await env.make_key()
    headers = env.auth(key)
    invalid = await env.client.post(base, headers=headers)
    assert invalid.status_code == 400
    assert docs.ErrorResponse.model_validate(invalid.json()).error.code == "missing_param"
    upload = await env.upload(key, headers={"Idempotency-Key": "response-contract"})
    assert upload.status_code == 202
    receipt = docs.ExtractionReceipt.model_validate(upload.json())
    assert set(upload.json()) == set(docs.ExtractionReceipt.model_fields)
    repeated = await env.upload(key, headers={"Idempotency-Key": "response-contract"})
    assert repeated.status_code == 200
    assert docs.Extraction.model_validate(repeated.json()).id == receipt.id
    url = f"{base}/{receipt.id}"
    image = await env.client.get(f"{url}/artifacts/original", headers=headers)
    assert image.headers["content-type"] == "image/png"
    assert image.content == PNG
    details = await env.client.get(url, params={"include_vision_calls": True}, headers=headers)
    assert docs.ExtractionDetail.model_validate(details.json()).vision_calls == []
    page = await env.client.get(base, headers=headers)
    assert docs.ExtractionPage.model_validate(page.json()).data[0].id == receipt.id
    canceled = await env.client.post(f"{url}/cancel", headers=headers)
    assert docs.Extraction.model_validate(canceled.json()).status == "canceled"
    conflict = await env.client.post(f"{url}/cancel", headers=headers)
    assert conflict.status_code == 409
    assert docs.ErrorResponse.model_validate(conflict.json()).error.code == "invalid_state"
