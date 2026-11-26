import io
from pathlib import Path

import models


def test_home_rewrite_catalogue_is_authenticated_and_type_specific(compat_asgi_client, admin_headers):
    client = compat_asgi_client
    assert client.get("/api/policy-rewrite/home/coverage-catalogue").status_code == 401

    response = client.get(
        "/api/policy-rewrite/home/coverage-catalogue?policy_type=condo",
        headers=admin_headers,
    )

    assert response.status_code == 200
    keys = {item["key"] for item in response.json["data"]["coverages"]}
    assert {"improvements_limit", "loss_assessment", "unit_owners_protection"} <= keys
    assert "dwelling_limit" not in keys
    assert "all_risk_contents" not in keys
    assert "contents_deductible" not in keys
    assert response.json["data"]["policy_fields"] == [
        {
            "key": "base_deductible",
            "label": "Base Deductible",
            "kind": "choice",
            "values": [500, 1000, 1500, 2000, 2500, 5000],
            "empty_label": "Not recorded",
        },
        {
            "key": "water_damage_deductible",
            "label": "Water Damage Deductible",
            "kind": "choice",
            "values": [500, 1000, 1500, 2000, 2500, 5000],
            "empty_label": "Not used / not recorded",
        },
    ]


def test_home_rewrite_parse_route_is_read_only_and_removes_temporary_pdf(
    compat_asgi_client, db, admin_headers, monkeypatch,
):
    from app.services.policy.rewrite_home import quote_preview

    captured = []
    preview = {"schema_version": 1, "policy_type": "tenant", "coverages": []}

    def parse(path):
        captured.append(path)
        assert Path(path).read_bytes() == b"fixture pdf"
        return preview

    monkeypatch.setattr(quote_preview, "parse_home_quote_preview", parse)
    before = tuple(model.query.count() for model in (
        models.PolicyRewriteQuote, models.PolicyTerm, models.HomePolicy,
    ))

    response = compat_asgi_client.post(
        "/api/policy-rewrite/home/parse-quote",
        data={"file": (io.BytesIO(b"fixture pdf"), "home.pdf")},
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert response.json["data"] == preview
    assert captured and not Path(captured[0]).exists()
    assert before == tuple(model.query.count() for model in (
        models.PolicyRewriteQuote, models.PolicyTerm, models.HomePolicy,
    ))


def test_home_rewrite_parse_route_rejects_non_pdf_and_returns_parser_errors(
    compat_asgi_client, admin_headers, monkeypatch,
):
    from app.services.policy.rewrite_home import quote_preview

    client = compat_asgi_client
    invalid_type = client.post(
        "/api/policy-rewrite/home/parse-quote",
        data={"file": (io.BytesIO(b"data"), "home.png")},
        headers=admin_headers,
    )
    assert invalid_type.status_code == 400

    monkeypatch.setattr(
        quote_preview,
        "parse_home_quote_preview",
        lambda _path: (_ for _ in ()).throw(ValueError("No readable Home PDF.")),
    )
    invalid_pdf = client.post(
        "/api/policy-rewrite/home/parse-quote",
        data={"file": (io.BytesIO(b"data"), "home.pdf")},
        headers=admin_headers,
    )
    assert invalid_pdf.status_code == 400
    assert invalid_pdf.json["message"] == "No readable Home PDF."