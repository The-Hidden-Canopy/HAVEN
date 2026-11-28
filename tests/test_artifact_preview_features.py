from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from haven.extensions.artifact_previews import (
    MAX_ARTIFACT_BYTES, artifact_feature_releases, artifact_feature_operations,
    creator_inspect, strata_inspect,
)
from haven.extensions.lifecycle import FeatureContext, FeatureLifecycle, FeatureLifecycleError


def b64(raw):
    return base64.b64encode(raw).decode("ascii")


def wire(value):
    return b64(json.dumps(value, ensure_ascii=True, allow_nan=False).encode())


def inspect(callback, kind, value):
    return callback(principal_id="owner", scope_id="scope", kind=kind, artifact_b64=wire(value))


def manifest():
    return {"format": {"major": 1, "minor": 0}, "project_id": "private-project",
            "title": "private title", "description": "no echo", "database": "project.db",
            "default_branch": "main", "default_time": "unknown",
            "canonical_crs": {"name": "private coordinate system"},
            "local_origin": {"latitude": 1.0, "longitude": 2.0, "height_m": 0.0}}


def scene():
    doc = {"format": {"major": 1, "minor": 0}, "project_id": "private-project",
           "project_title": "private title", "branch": "main", "time": "1920", "seed": 0,
           "entities": [{"entity": {"canonical_name": "private place"}, "state": {}, "geometry": {}},
                        {"entity": {}, "state": {}, "geometry": None}],
           "assertions": [{"claim": "private claim"}],
           "compiler": {"name": "strata-python", "version": "0.1.0"}}
    canonical = json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    doc["root_hash"] = hashlib.sha256(canonical).hexdigest()
    return doc


def prepared():
    return (
        "CARTOGRAPHER_PREPARED_SCENE 1\n"
        f'SOURCE "private.namespace" 7 {"a"*64}\n'
        f'PROFILE "portable" {"b"*64}\n'
        "COORDINATES 0.01 0 2 1\n"
        "PRODUCTS 1\n"
        f'PRODUCT "mesh.10.render" 0 2 {"c"*64} "products/private.bin"\n'
        "ASSETS 0\nNODES 0\nMATERIAL_BINDINGS 0\nDEPENDENCIES 0\n"
        "CAPABILITIES 0\nCORRESPONDENCES 0\nEXTENSION_BINDINGS 0\nEND\n"
    ).encode()


def carto():
    return (
        'CARTOGRAPHER_PROJECT 34\nAUTHORING "cartographer.authoring" "meters" "right_handed_y_up"\n'
        'SOURCE_NAMESPACE "private.namespace"\nNAME "private title"\nREVISION 4\n'
        'OBJECTS 1\nOBJECT 1 0 "private object" 0 0 0 0 0 0 1 1 1 1 1 0 1\n'
        'MESHES 1\nMESH 1 2\nEND\n'
    ).encode()


def vanta():
    return {"project_format_version": 41, "engine_compatibility_version": 1,
            "project": {"name": "private scene"},
            "world": {"snapshot_format_version": 4, "seed": 0, "revision": 4, "tick": 2,
                      "entities": [{"index": 0, "generation": 1, "private": "for review only"}]},
            "editor": {"entities": [{}]}, "assets": [{}],
            "evidence": {"schema_version": 1, "source_revision": 4, "target_revision": 4,
                         "source_digest": 100, "target_digest": 100}}


class ArtifactPreviewTests(unittest.TestCase):
    def raw(self, callback, kind, raw):
        return callback(principal_id="owner", scope_id="scope", kind=kind, artifact_b64=b64(raw))

    def assert_code(self, code, operation, *args, **kwargs):
        with self.assertRaises(FeatureLifecycleError) as caught:
            operation(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)

    def test_no_selection_reports_real_supported_kinds(self):
        for op in (strata_inspect, creator_inspect):
            result = op(principal_id="owner", scope_id="scope")
            self.assertEqual(result["status"], "no_artifact_selected")
            self.assertEqual(result["max_artifact_bytes"], MAX_ARTIFACT_BYTES)
            self.assertNotIn("summary", result)

    def test_strata_manifest_no_db_access_or_private_echo(self):
        result = inspect(strata_inspect, "strata-manifest", manifest())
        self.assertTrue(result["summary"]["canonical_crs_declared"])
        self.assertFalse(result["summary"]["database_inspected"])
        self.assertNotIn("private", json.dumps(result))
        doc = manifest()
        doc["database"] = "other.db"
        self.assert_code("artifact_unsupported", inspect, strata_inspect, "strata-manifest", doc)

    def test_strata_scene_actual_canonical_digest_and_tamper_refusal(self):
        doc = scene()
        result = inspect(strata_inspect, "strata-scene", doc)
        self.assertEqual(result["summary"]["scene_entity_entries"], 2)
        self.assertEqual(result["summary"]["geometry_entries"], 1)
        self.assertEqual(result["summary"]["applied_assertion_entries"], 1)
        self.assertTrue(result["summary"]["root_hash_verified"])
        self.assertFalse(result["summary"]["historical_truth_verified"])
        self.assertNotIn("private", json.dumps(result))
        doc["entities"][0]["state"]["changed"] = True
        self.assert_code("artifact_integrity_mismatch", inspect, strata_inspect, "strata-scene", doc)

    def test_strata_citations_and_provenance_are_bounded_claims_only(self):
        citations = {"project_id":"private project","branch":"private branch","time":"private time",
                     "sources":[{"source_id":"private source","project_id":"private project",
                     "title":"private title","source_kind":"archive","metadata":{"note":"private note"},
                     "uri":"https://private.invalid/","content_hash":"a"*64}]}
        provenance = {"project_id":"private project","root_hash":"b"*64,"records":[{
                     "provenance_id":"private record","project_id":"private project","operation":"private op",
                     "tool":"private tool","inputs":["private input"],"ai_model":{"prompt":"private prompt"},
                     "parameters_hash":"c"*64,"output_hash":"d"*64}]}
        c = inspect(strata_inspect, "strata-citations", citations)["summary"]
        p = inspect(strata_inspect, "strata-provenance", provenance)["summary"]
        self.assertEqual(c["source_records"], 1)
        self.assertEqual(c["sources_with_declared_content_digest"], 1)
        self.assertFalse(c["source_bytes_verified"])
        self.assertEqual(p["provenance_records"], 1)
        self.assertEqual(p["records_with_declared_output_digest"], 1)
        self.assertFalse(p["scene_root_digest_verified"])
        self.assertFalse(c["historical_truth_verified"] or p["historical_truth_verified"])
        self.assertNotIn("private", json.dumps([c,p]))
        citations["sources"].append(dict(citations["sources"][0]))
        self.assert_code("artifact_invalid", inspect, strata_inspect, "strata-citations", citations)
        provenance["records"][0]["project_id"] = "mismatched project"
        self.assert_code("artifact_invalid", inspect, strata_inspect, "strata-provenance", provenance)

    def test_carto_native_preamble_without_full_mesh_claim(self):
        raw = carto()
        result = self.raw(creator_inspect, "cartographer-project", raw)
        self.assertEqual(result["artifact_byte_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(result["summary"]["source_revision"], 4)
        self.assertEqual(result["summary"]["object_records"], 1)
        self.assertEqual(result["summary"]["declared_meshes"], 1)
        self.assertFalse(result["summary"]["mesh_payload_validated"])
        self.assertNotIn("private", json.dumps(result))
        self.assert_code("artifact_invalid", self.raw, creator_inspect, "cartographer-project",
                         raw.replace(b"OBJECTS 1", b"OBJECTS 2"))

    def test_prepared_records_not_product_admission(self):
        raw = prepared()
        result = self.raw(creator_inspect, "cartographer-prepared", raw)
        self.assertEqual(result["summary"]["record_counts"]["products"], 1)
        self.assertEqual(result["summary"]["source_digest_declared"], "a"*64)
        self.assertFalse(result["summary"]["product_bytes_inspected"])
        self.assertFalse(result["summary"]["consumer_admission_verified"])
        self.assertNotIn("products/private.bin", json.dumps(result))
        self.assert_code("artifact_invalid", self.raw, creator_inspect, "cartographer-prepared",
                         raw.replace(b"PRODUCTS 1", b"PRODUCTS 2"))
        self.assert_code("artifact_invalid", self.raw, creator_inspect, "cartographer-prepared",
                         raw+b"anything\n")
        old = raw.replace(b"EXTENSION_BINDINGS 0\n", b"")
        self.assertEqual(self.raw(creator_inspect, "cartographer-prepared", old)
                         ["summary"]["record_counts"]["extension_bindings"], 0)

    def test_vanta_metadata_and_legacy(self):
        result = inspect(creator_inspect, "vanta-project", vanta())
        self.assertEqual(result["summary"]["world_revision"], 4)
        self.assertEqual(result["summary"]["world_entity_records"], 1)
        self.assertEqual(result["summary"]["asset_records"], 1)
        self.assertEqual(result["summary"]["evidence_declared"]["source_digest"], 100)
        self.assertFalse(result["summary"]["evidence_digest_verified"])
        self.assertNotIn("private", json.dumps(result))
        legacy = {"format": 1, "seed": 0, "revision": 4, "tick": 0, "entities": [{}]}
        result = inspect(creator_inspect, "vanta-project", legacy)
        self.assertEqual(result["summary"]["project_format_version"], 1)
        self.assertIsNone(result["summary"]["editor_entity_records"])

    def test_format_kind_and_version_mismatch(self):
        self.assert_code("artifact_unsupported", inspect, creator_inspect, "strata-manifest", manifest())
        doc = vanta()
        doc["project_format_version"] = 42
        self.assert_code("artifact_unsupported", inspect, creator_inspect, "vanta-project", doc)
        doc = manifest()
        doc["format"]["major"] = 2
        self.assert_code("artifact_unsupported", inspect, strata_inspect, "strata-manifest", doc)

    def test_bounded_input_refusals(self):
        self.assert_code("artifact_too_large", self.raw, strata_inspect, "strata-manifest",
                         b" "*(MAX_ARTIFACT_BYTES+1))
        for raw in (b'{"format":{},"format":{}}', b'{"x":NaN}', b'{"x":1e999}', b'\xff',
                    b'{"x":true} trailing'):
            self.assert_code("artifact_invalid", self.raw, strata_inspect, "strata-manifest", raw)
        self.assert_code("artifact_too_large", self.raw, strata_inspect, "strata-manifest",
                         b'{"x":'+b'['*33+b'0'+b']'*33+b'}')
        self.assert_code("artifact_too_large", self.raw, strata_inspect, "strata-manifest",
                         b'{"x":'+b'9'*21+b'}')
        self.assert_code("artifact_invalid", strata_inspect, principal_id="owner", scope_id="scope",
                         kind="strata-manifest", artifact_b64="not base64")
        with self.assertRaises(TypeError):
            creator_inspect(principal_id="owner", scope_id="scope", kind="vanta-project", path="private.json")

    def test_real_feature_lifecycle_owner_authorized_read_only(self):
        context = FeatureContext("owner", "scope")
        allowed = {"features.install", "features.enable", "features.run", "features.disable",
                   "features.list", "features.status", "strata.inspect", "creator.inspect"}
        requests = []
        def authorize(principal, scope, operation):
            requests.append((principal, scope, operation))
            return principal == "owner" and scope == "scope" and operation in allowed
        with tempfile.TemporaryDirectory() as temp:
            lifecycle = FeatureLifecycle(Path(temp)/"features.json",
                releases=artifact_feature_releases(), authorize=authorize,
                service_operations=artifact_feature_operations())
            try:
                for feature, kind, content, operation in (
                    ("haven.strata", "strata-manifest", wire(manifest()), "strata.inspect"),
                    ("haven.creator", "vanta-project", wire(vanta()), "creator.inspect"),
                ):
                    lifecycle.stage(feature, "0.1.0", context=context)
                    lifecycle.install(feature, context=context)
                    self.assert_code("disabled", lifecycle.run, feature, "inspect", context=context)
                    lifecycle.enable(feature, context=context)
                    self.assert_code("unknown_command", lifecycle.run, feature, "execute", context=context)
                    result = lifecycle.run(feature, "inspect", context=context,
                        params={"kind": kind, "artifact_b64": content})
                    self.assertTrue(result["result"]["local_read_only"])
                    self.assertIn(("owner", "scope", operation), requests)
                    self.assert_code("scope_denied", lifecycle.run, feature, "inspect",
                                     context=FeatureContext("other", "scope"))
                    allowed.remove(operation)
                    self.assert_code("scope_denied", lifecycle.run, feature, "inspect", context=context)
                    self.assert_code("disabled", lifecycle.run, feature, "inspect", context=context)
                    allowed.add(operation)
            finally:
                lifecycle.close()


if __name__ == "__main__":
    unittest.main()
