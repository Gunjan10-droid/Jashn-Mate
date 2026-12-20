from __future__ import annotations

import io
import sys
import types

import pytest

from festi_agent.aws_services import SageMakerAdapter, S3ArtifactStore, aws_status
from festi_agent.cognito import CognitoAuthError, CognitoAuthenticator
from festi_agent.config import Settings
from festi_agent.dynamo_store import DynamoDBStore
from festi_agent.rds_store import RDSDataStore
from festi_agent.store import Store, build_store


def _fake_boto3(client):
    calls = []

    class FakeBoto3:
        @staticmethod
        def client(service, region_name=None):
            calls.append((service, region_name))
            return client

    return types.SimpleNamespace(client=FakeBoto3.client), calls


def test_aws_status_reports_all_optional_services():
    settings = Settings(
        store_path="",
        dynamodb_table="agent-state",
        s3_bucket="festsync-artifacts",
        cognito_user_pool_id="pool-1",
        cognito_app_client_id="client-1",
        cognito_required=True,
        sagemaker_endpoint_name="festsync-ranker",
    )
    status = aws_status(settings)
    assert status["ok"] is True
    assert status["dynamodb"]["configured"] is True
    assert status["dynamodb"]["backend"] == "dynamodb"
    assert status["s3"]["configured"] is True
    assert status["cognito"]["configured"] is True
    assert status["cognito"]["required"] is True
    assert status["sagemaker"]["configured"] is True
    assert status["rds"]["configured"] is False
    assert {"agentcore", "lambda", "api_gateway", "ses", "s3", "dynamodb", "rds", "cognito", "sagemaker", "cloudwatch"} <= set(status)


def test_dynamodb_store_round_trip_with_fake_client(monkeypatch):
    items = {}

    class FakeDynamo:
        def get_item(self, **kwargs):
            return {"Item": items.get((kwargs["Key"]["pk"]["S"], kwargs["Key"]["sk"]["S"]))}

        def put_item(self, **kwargs):
            item = kwargs["Item"]
            items[(item["pk"]["S"], item["sk"]["S"])] = item
            return {"ResponseMetadata": {"HTTPStatusCode": 200}}

    fake, calls = _fake_boto3(FakeDynamo())
    monkeypatch.setitem(sys.modules, "boto3", fake)
    monkeypatch.setattr("festi_agent.dynamo_store.DynamoDBStore._get_client", lambda self: (FakeDynamo(), None))

    store = DynamoDBStore("agent-state", region="ap-south-1")
    event = store.create_event("u1", {"title": "Diwali", "start": "2026-12-20T19:00:00+05:30"})
    assert store.backend_status()["backend"] == "dynamodb"
    assert items

    # New process/instance reads the persisted document.
    other = DynamoDBStore("agent-state", region="ap-south-1")
    assert other.get_event("u1", event["id"])["title"] == "Diwali"
    assert other.list_events("u1")[0]["id"] == event["id"]


def test_rds_data_store_round_trip_with_fake_client(monkeypatch):
    state = {"payload": None}

    class FakeRDS:
        def execute_statement(self, **kwargs):
            sql = kwargs["sql"]
            params = {item["name"]: item["value"].get("stringValue") for item in kwargs.get("parameters", [])}
            if sql.startswith("CREATE"):
                return {"records": []}
            if sql.startswith("SELECT"):
                return {"records": [[{"stringValue": state["payload"]}]] if state["payload"] else []}
            if sql.startswith("INSERT"):
                state["payload"] = params["payload"]
                return {"numberOfRecordsUpdated": 1}
            raise AssertionError(sql)

    monkeypatch.setattr("festi_agent.rds_store.RDSDataStore._get_client", lambda self: (FakeRDS(), None))
    store = RDSDataStore("arn:cluster", "arn:secret", "festsync", region="ap-south-1")
    plan = store.create_plan("u2", {"occasion": "party", "date": "2026-12-20"})
    assert state["payload"]
    other = RDSDataStore("arn:cluster", "arn:secret", "festsync", region="ap-south-1")
    assert other.get_plan("u2", plan["id"])["occasion"] == "party"
    assert other.backend_status()["backend"] == "rds"


def test_build_store_selects_backends(monkeypatch):
    monkeypatch.setattr("festi_agent.dynamo_store.DynamoDBStore._get_client", lambda self: (None, "offline"))
    monkeypatch.setattr("festi_agent.rds_store.RDSDataStore._get_client", lambda self: (None, "offline"))
    dyn = build_store("", settings=Settings(store_path="", store_backend="dynamodb", dynamodb_table="state-table"))
    assert isinstance(dyn, DynamoDBStore)
    rds = build_store("", settings=Settings(store_path="", store_backend="rds", rds_cluster_arn="arn:c", rds_secret_arn="arn:s"))
    assert isinstance(rds, RDSDataStore)
    mem = build_store("", settings=Settings(store_path="", store_backend="memory"))
    assert isinstance(mem, Store) and mem.path is None


def test_s3_artifact_store_operations(monkeypatch):
    objects = {}

    class Body:
        def __init__(self, data):
            self._data = data

        def read(self):
            return self._data

    class FakeS3:
        def put_object(self, **kwargs):
            objects[kwargs["Key"]] = {"Body": kwargs["Body"], "ContentType": kwargs["ContentType"], "Metadata": kwargs.get("Metadata", {})}
            return {"ETag": '"etag"'}

        def get_object(self, **kwargs):
            item = objects[kwargs["Key"]]
            return {"Body": Body(item["Body"]), "ContentType": item["ContentType"]}

        def list_objects_v2(self, **kwargs):
            prefix = kwargs.get("Prefix", "")
            keys = [key for key in objects if key.startswith(prefix)]
            return {"Contents": [{"Key": key, "Size": len(objects[key]["Body"]), "ETag": '"e"'} for key in keys]}

        def generate_presigned_url(self, operation, Params, ExpiresIn):
            return f"https://s3.example/{Params['Bucket']}/{Params['Key']}?expires={ExpiresIn}"

        def delete_object(self, **kwargs):
            objects.pop(kwargs["Key"], None)

    monkeypatch.setattr("festi_agent.aws_services._boto_client", lambda service, region=None: (FakeS3() if service == "s3" else None, None if service == "s3" else "offline"))
    store = S3ArtifactStore(Settings(s3_bucket="bucket", s3_prefix="agent", store_path=""))
    put = store.put_text("user/1", "reports/plan.txt", "hello world")
    assert put["ok"] is True and put["key"].startswith("agent/user_1/reports/plan.txt")
    got = store.get_bytes("user/1", "reports/plan.txt")
    assert got["ok"] is True and got["data"] == b"hello world"
    listed = store.list_objects("user/1", prefix="reports")
    assert listed["count"] == 1 and listed["objects"][0]["key"].endswith("reports/plan.txt")
    presigned = store.presign_get("user/1", "reports/plan.txt", expires_in=120)
    assert presigned["ok"] is True and "expires=120" in presigned["url"]
    assert store.delete("user/1", "reports/plan.txt")["deleted"] is True
    assert store.get_bytes("user/1", "reports/plan.txt")["ok"] is False


def test_sagemaker_adapter_predict(monkeypatch):
    class FakeRuntime:
        def invoke_endpoint(self, **kwargs):
            assert kwargs["EndpointName"] == "festsync-ranker"
            return {"Body": io.BytesIO(b'{"score": 0.91}'), "ContentType": "application/json", "InvokedProductionVariant": "AllTraffic"}

    monkeypatch.setattr("festi_agent.aws_services._boto_client", lambda service, region=None: (FakeRuntime(), None) if service == "sagemaker-runtime" else (None, "offline"))
    adapter = SageMakerAdapter(Settings(sagemaker_endpoint_name="festsync-ranker", store_path=""))
    result = adapter.predict({"features": [1, 2, 3]})
    assert result["ok"] is True and result["prediction"] == {"score": 0.91}


def test_cognito_authenticator_rejects_missing_and_verifies_token(monkeypatch):
    settings = Settings(store_path="", cognito_user_pool_id="us-east-1_POOL", cognito_app_client_id="client123", cognito_region="us-east-1")
    auth = CognitoAuthenticator(settings)
    with pytest.raises(CognitoAuthError):
        auth.verify("")

    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa

    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()
    token = jwt.encode(
        {"sub": "user-1", "iss": auth.issuer, "client_id": "client123", "token_use": "access", "exp": 9999999999},
        private_key,
        algorithm="RS256",
    )

    class FakeJwks:
        def get_signing_key_from_jwt(self, _token):
            return types.SimpleNamespace(key=public_key)

    monkeypatch.setattr(auth, "_client", lambda: FakeJwks())
    invalid = jwt.encode(
        {"sub": "user-1", "iss": auth.issuer, "aud": "client123", "token_use": "id", "exp": 9999999999},
        private_key,
        algorithm="RS256",
    )
    with pytest.raises(CognitoAuthError):
        auth.verify(f"Bearer {invalid}")
    claims = auth.verify(f"Bearer {token}")
    assert claims["sub"] == "user-1" and claims["token_use"] == "access"


def test_aws_api_endpoints_fail_open_and_cognito_middleware(monkeypatch):
    from fastapi.testclient import TestClient
    import app as app_module

    client = TestClient(app_module.app)
    status = client.get("/agent/aws/status")
    assert status.status_code == 200
    body = status.json()
    assert {"dynamodb", "rds", "s3", "sagemaker", "cognito", "agentcore"} <= set(body)

    s3 = client.post("/agent/aws/s3/artifacts", json={"user_id": "u", "key": "x", "text": "hi"})
    assert s3.status_code == 503
    sm = client.post("/agent/aws/sagemaker/predict", json={"user_id": "u", "input": {"x": 1}})
    assert sm.status_code == 503

    monkeypatch.setattr(app_module.settings, "cognito_user_pool_id", "us-east-1_POOL")
    monkeypatch.setattr(app_module.settings, "cognito_app_client_id", "client")
    monkeypatch.setattr(app_module.settings, "cognito_region", "us-east-1")
    unauthorized = client.get("/agent/tools")
    assert unauthorized.status_code == 401
    # A browser preflight carries no token; it must still get CORS headers, while the real request stays protected.
    preflight = client.options("/agent/chat", headers={
        "Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"})
    assert preflight.status_code == 200 and preflight.headers.get("access-control-allow-origin")
    assert client.post("/agent/chat", json={"user_id": "u", "message": "hi"}).status_code == 401
    assert client.get("/health").status_code == 200
    monkeypatch.setattr(app_module.CognitoAuthenticator, "verify", lambda self, token: {"sub": "u-1", "email": "u@example.com"})
    me = client.get("/agent/auth/me", headers={"Authorization": "Bearer test"})
    assert me.status_code == 200 and me.json()["authenticated"] is True
    assert me.json()["claims"]["sub"] == "u-1"
