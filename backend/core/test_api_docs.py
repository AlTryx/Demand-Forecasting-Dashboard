import tempfile
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase
from rest_framework.schemas.generators import EndpointEnumerator

ALIASES_LEFT_OUT = {"/api/products/{pk}/stock-history/"}
NOT_DOCUMENTED = ("/api/schema/", "/api/docs/", "/admin/")


def normalised(path):
    out, depth = "", 0
    for char in path:
        if char == "{":
            depth, out = depth + 1, out + "{"
        elif char == "}":
            depth, out = depth - 1, out + "}"
        elif depth == 0:
            out += char
    return out


class ApiDocsTests(TestCase):
    def test_docs_page_and_schema_are_served(self):
        self.assertEqual(self.client.get("/api/docs/").status_code, 200)
        self.assertEqual(self.client.get("/api/schema/").status_code, 200)

    def test_schema_has_no_warnings(self):
        with tempfile.TemporaryDirectory() as folder:
            call_command("spectacular", "--validate", "--fail-on-warn", file=str(Path(folder) / "schema.yml"))

    def test_every_endpoint_is_in_the_schema(self):
        schema = self.client.get("/api/schema/", HTTP_ACCEPT="application/json").json()
        documented = {(normalised(path), method.upper()) for path, item in schema["paths"].items() for method in item}
        for path, method, _ in EndpointEnumerator().get_api_endpoints():
            if path.startswith(NOT_DOCUMENTED) or path in ALIASES_LEFT_OUT or method == "OPTIONS":
                continue
            with self.subTest(path=path, method=method):
                self.assertIn((normalised(path), method), documented)
