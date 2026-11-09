"""Pruebas de importación. La integración requiere PGlite en memoria en 127.0.0.1."""

import json
import os
import re
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

from services.detection.repository import COUNTS, REPO, RUN, PersistenceError, check_windows, load_run, write_batch


MIGRATIONS = REPO / "scripts/db/migrations"
MIGRATION = MIGRATIONS / "0012_sprint02_detection_access.sql"


has_operational_run = all((RUN / name).is_file() for name in ("report.json", "detections.json", "alerts.json"))


@unittest.skipUnless(has_operational_run, "requiere los artefactos operativos reservados de run-02")
class BatchTest(unittest.TestCase):
    def test_existing_artifacts_and_stable_ids(self):
        batch = load_run()
        self.assertEqual(batch, load_run())
        self.assertEqual((len(batch.detections), len(batch.alerts)), (281, 21))
        self.assertEqual(len({row[0] for row in batch.detections}), 281)
        self.assertEqual(len({row[0] for row in batch.alerts}), 21)
        self.assertEqual(set(batch.model[3]), {"n_estimators", "max_samples", "contamination", "random_state",
                                               "threshold", "source", "scikit_learn_version"})

    def test_missing_or_duplicate_prediction_is_rejected_before_connecting(self):
        with tempfile.TemporaryDirectory(dir=RUN.parent) as folder:
            folder = Path(folder)
            for name in ("report.json", "alerts.json"):
                (folder / name).write_bytes((RUN / name).read_bytes())
            predictions = json.loads((RUN / "detections.json").read_text(encoding="utf-8"))
            for rows in (predictions[1:], predictions[:-1] + predictions[:1]):
                (folder / "detections.json").write_text(json.dumps(rows), encoding="utf-8")
                with self.assertRaises(PersistenceError):
                    load_run(folder)


@unittest.skipUnless(os.getenv("SPRINT02_TEST_PGLITE_PORT"), "requiere PGlite en memoria en 127.0.0.1")
@unittest.skipUnless(has_operational_run, "requiere los artefactos operativos reservados de run-02")
class LocalPostgresTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        port = int(os.environ["SPRINT02_TEST_PGLITE_PORT"])
        cls.connection = psycopg.connect(host="127.0.0.1", port=port, user="postgres", dbname="postgres",
                                          password="postgres", sslmode="disable", gssencmode="disable", connect_timeout=3,
                                          autocommit=True, prepare_threshold=None)
        cls.addClassCleanup(cls.connection.close)
        conn = cls.connection
        version, empty = conn.execute("""
            SELECT version(), NOT EXISTS (
                SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                WHERE n.nspname='public' AND c.relkind IN ('r','p','v','m','f')
            )
        """).fetchone()
        if "Emscripten" not in version or not empty:
            raise RuntimeError("Se requiere una instancia PGlite vacía y descartable.")
        cls.batch = load_run()
        original = (MIGRATIONS / "0001_initial_schema.sql").read_text(encoding="utf-8")
        tables = ("actors", "feature_windows", "model_versions", "detection_results", "alerts")
        # Fixture con la definición de las cinco tablas pertinentes, sin aplicar migraciones de Sprint 1.
        with conn.transaction():
            for name in tables:
                ddl = re.search(rf"create table if not exists public\.{name} \(.*?\n\);", original, re.S)[0]
                conn.execute(ddl)
                conn.execute(f"ALTER TABLE public.{name} ENABLE ROW LEVEL SECURITY")
            conn.execute("""
                CREATE ROLE pipeline_runner LOGIN;
                CREATE ROLE pipeline_featurizer NOLOGIN;
                CREATE ROLE anon NOLOGIN;
                CREATE ROLE authenticated NOLOGIN;
                CREATE ROLE service_role NOLOGIN;
                GRANT pipeline_featurizer TO pipeline_runner WITH INHERIT FALSE, SET TRUE, ADMIN FALSE;
                ALTER TABLE public.feature_windows ADD COLUMN lifecycle text NOT NULL DEFAULT 'active';
                CREATE VIEW public.active_feature_windows WITH (security_invoker=true) AS
                    SELECT * FROM public.feature_windows WHERE lifecycle='active';
                GRANT SELECT ON public.actors, public.feature_windows, public.active_feature_windows TO pipeline_featurizer;
                CREATE POLICY test_actors_read ON public.actors FOR SELECT TO pipeline_featurizer USING (is_synthetic);
                CREATE POLICY test_windows_read ON public.feature_windows FOR SELECT TO pipeline_featurizer USING (is_synthetic);
                CREATE TABLE public.raw_events (id integer PRIMARY KEY);
                CREATE TABLE public.normalized_events (id integer PRIMARY KEY);
                INSERT INTO public.raw_events VALUES (1);
                INSERT INTO public.normalized_events VALUES (1);
            """)
            actor_codes = sorted({window[0] for window in cls.batch.windows.values()})
            conn.execute("INSERT INTO public.actors (actor_code) SELECT unnest(%s::text[])", (actor_codes,))
            for key, (code, start, end, version, vector, fingerprint) in cls.batch.windows.items():
                conn.execute("""
                    INSERT INTO public.feature_windows (id,actor_id,window_start,window_end,pipeline_version,features)
                    VALUES (%s,(SELECT id FROM public.actors WHERE actor_code=%s),%s,%s,%s,%s)
                """, (key, code, start, end, version, Jsonb({"vector": vector, "metadata": {
                    "partition": "test", "input_fingerprint_sha256": fingerprint,
                }})))
            conn.execute(MIGRATION.read_text(encoding="utf-8"))
        conn.execute("SET extra_float_digits = 0")

    def setUp(self):
        self.connection.execute("TRUNCATE public.alerts, public.detection_results, public.model_versions")

    def counts(self):
        return self.connection.execute("""
            SELECT (SELECT count(*) FROM public.model_versions), (SELECT count(*) FROM public.detection_results),
                   (SELECT count(*) FROM public.alerts)
        """).fetchone()

    def as_writer(self, batch):
        self.connection.execute("SET ROLE pipeline_detector")
        try:
            return write_batch(self.connection, batch)
        finally:
            self.connection.execute("RESET ROLE")

    def test_exact_counts_idempotence_and_reviewed_status(self):
        self.assertEqual(self.as_writer(self.batch), {"inserted": COUNTS, "present": COUNTS})
        alert_id = self.batch.alerts[0][0]
        self.connection.execute("UPDATE public.alerts SET status='closed' WHERE id=%s", (alert_id,))
        repeat = self.as_writer(self.batch)
        self.assertEqual(repeat["inserted"], dict.fromkeys(COUNTS, 0))
        self.assertEqual(self.counts(), (1, 281, 21))
        self.assertEqual(self.connection.execute("SELECT status FROM public.alerts WHERE id=%s", (alert_id,)).fetchone(),
                         ("closed",))
        self.assertEqual(self.connection.execute("""
            SELECT (SELECT count(*) FROM public.feature_windows), (SELECT count(*) FROM public.raw_events),
                   (SELECT count(*) FROM public.normalized_events)
        """).fetchone(), (281, 1, 1))

    def test_invalid_last_alert_rolls_back_the_full_batch(self):
        invalid = list(self.batch.alerts[-1])
        invalid[2] = "invalid-severity"
        bad = replace(self.batch, alerts=self.batch.alerts[:-1] + [tuple(invalid)])
        with self.assertRaises(psycopg.errors.CheckViolation):
            self.as_writer(bad)
        self.assertEqual(self.counts(), (0, 0, 0))

    def test_permissions_and_window_preflight(self):
        with self.connection.transaction():
            self.connection.execute("SET TRANSACTION READ ONLY")
            self.connection.execute("SET LOCAL ROLE pipeline_runner")
            check_windows(self.connection, self.batch)
        memberships = self.connection.execute("""
            SELECT pg_has_role('pipeline_runner','pipeline_detector','MEMBER'),
                   has_any_column_privilege('anon','public.alerts','SELECT,INSERT'),
                   has_any_column_privilege('authenticated','public.alerts','SELECT,INSERT'),
                   has_any_column_privilege('service_role','public.alerts','SELECT,INSERT')
        """).fetchone()
        self.assertEqual(memberships, (False, False, False, False))
        with self.connection.transaction():
            self.connection.execute("SET LOCAL ROLE pipeline_detector")
            for query in ("UPDATE public.alerts SET status='closed'", "DELETE FROM public.detection_results",
                          "SELECT id FROM public.feature_windows", "INSERT INTO public.raw_events VALUES (2)",
                          "INSERT INTO public.normalized_events VALUES (2)"):
                with self.assertRaises(psycopg.errors.InsufficientPrivilege), self.connection.transaction():
                    self.connection.execute(query)
            model = self.batch.model
            with self.assertRaises(psycopg.errors.InsufficientPrivilege), self.connection.transaction():
                self.connection.execute("""
                    INSERT INTO public.model_versions (id,model_name,model_version,parameters,feature_schema_version)
                    VALUES (%s,%s,%s,%s,%s)
                """, (*model[:3], Jsonb({**model[3], "source": "different-run"}), model[4]))


if __name__ == "__main__":
    unittest.main()
