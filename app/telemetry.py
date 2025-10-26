from opentelemetry import trace, metrics, _logs
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor

from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.logging import LoggingInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.requests import RequestsInstrumentor
from opentelemetry.instrumentation.pymongo import PymongoInstrumentor

def setup_telemetry(app):
  resource = Resource.create({
    "service.name": "video-api",
    "service.version": "1.2.3",
    "deployment.environment": "production",
  })

  # Tracing
  tracer_provider = TracerProvider(resource=resource)
  trace_exporter = OTLPSpanExporter()
  tracer_provider.add_span_processor(BatchSpanProcessor(trace_exporter))
  trace.set_tracer_provider(tracer_provider)

  # Logging (optional: you can add OTLP log exporter similarly if desired)
  logger_provider = LoggerProvider(resource=resource)
  # logger_provider.add_log_record_processor(BatchLogRecordProcessor())
  _logs.set_logger_provider(logger_provider)
  LoggingInstrumentor().instrument(set_logging_format=True)

  # Auto-instrument dependencies
  FastAPIInstrumentor().instrument_app(app)
  HTTPXClientInstrumentor().instrument()
  RequestsInstrumentor().instrument()
  PymongoInstrumentor().instrument()
