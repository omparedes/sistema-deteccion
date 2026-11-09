-- Ejecutar en una transacción independiente, previa autorización.
-- La credencial de pipeline_detector se configura por separado.
DO $guard$
BEGIN
    IF (SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relname IN ('model_versions', 'detection_results', 'alerts')
          AND c.relkind = 'r' AND c.relrowsecurity) <> 3 THEN
        RAISE EXCEPTION 'SPRINT02_RLS_REQUIRED';
    END IF;
END
$guard$;

CREATE ROLE pipeline_detector LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE
    NOREPLICATION NOBYPASSRLS PASSWORD NULL;
GRANT USAGE ON SCHEMA public TO pipeline_detector;

GRANT SELECT (id, model_name, model_version, parameters, feature_schema_version),
      INSERT (id, model_name, model_version, parameters, feature_schema_version)
    ON public.model_versions TO pipeline_detector;
GRANT SELECT (id, feature_window_id, model_version_id, anomaly_score),
      INSERT (id, feature_window_id, model_version_id, anomaly_score)
    ON public.detection_results TO pipeline_detector;
GRANT SELECT (id, detection_result_id, severity, status, explanation),
      INSERT (id, detection_result_id, severity, status, explanation)
    ON public.alerts TO pipeline_detector;

CREATE POLICY sprint02_model_read ON public.model_versions FOR SELECT TO pipeline_detector
    USING (model_name = 'IsolationForest' AND feature_schema_version = 'features-v1'
           AND parameters->>'source' = 'synthetic-v2/run-02');
CREATE POLICY sprint02_model_insert ON public.model_versions FOR INSERT TO pipeline_detector
    WITH CHECK (model_name = 'IsolationForest' AND feature_schema_version = 'features-v1'
                AND parameters->>'source' = 'synthetic-v2/run-02'
                AND CASE WHEN jsonb_typeof(parameters->'threshold') = 'number'
                         THEN (parameters->>'threshold')::numeric BETWEEN 0 AND 1 ELSE false END);

CREATE POLICY sprint02_detection_read ON public.detection_results FOR SELECT TO pipeline_detector
    USING (EXISTS (SELECT 1 FROM public.model_versions m WHERE m.id = detection_results.model_version_id));
CREATE POLICY sprint02_detection_insert ON public.detection_results FOR INSERT TO pipeline_detector
    WITH CHECK (anomaly_score IS NOT NULL AND anomaly_score BETWEEN 0 AND 1
                AND EXISTS (SELECT 1 FROM public.model_versions m WHERE m.id = detection_results.model_version_id));

CREATE POLICY sprint02_alert_read ON public.alerts FOR SELECT TO pipeline_detector
    USING (EXISTS (SELECT 1 FROM public.detection_results d WHERE d.id = alerts.detection_result_id));
CREATE POLICY sprint02_alert_insert ON public.alerts FOR INSERT TO pipeline_detector
    WITH CHECK (status = 'open' AND EXISTS (
        SELECT 1 FROM public.detection_results d JOIN public.model_versions m ON m.id = d.model_version_id
        WHERE d.id = alerts.detection_result_id AND d.anomaly_score > (m.parameters->>'threshold')::double precision
    ));
