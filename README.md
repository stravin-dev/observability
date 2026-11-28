# Stravin Observability

Shared local LGTM (Loki, Grafana, Tempo, Prometheus) stack and central OpenTelemetry Collector gateway for Stravin local development.

Both `stravin-dev/core` and `stravin-dev/platform` per-stack OTel collectors join the shared `stravin-obs` Docker network and forward traces, metrics, and logs to `otel-gateway:4317` (gRPC) or `otel-gateway:4318` (HTTP).

## Quickstart

Start the shared observability stack **before** starting `stravin-dev/core` or `stravin-dev/platform`:

```bash
make up
```

Stop the stack:

```bash
make down
```

Validate Compose, YAML configs, and dashboard JSON:

```bash
make validate
```

## Endpoints & Ports

| Service | Host Port | Container Address (`stravin-obs`) | Purpose |
| --- | --- | --- | --- |
| Grafana | `http://localhost:3001` | `grafana:3000` | Dashboards & Explore (anonymous Admin; port `3001` avoids colliding with `stravin-web :3000`) |
| Prometheus | `http://localhost:9090` | `prometheus:9090` | Metrics (OTLP receiver, remote-write receiver, exemplar storage) |
| Tempo | `http://localhost:3200` | `tempo:3200` / `tempo:4317` | Distributed tracing + service-graph & span-metrics generator |
| Loki | `http://localhost:3100` | `loki:3100` | Structured log aggregation (native OTLP ingestion) |
| OTel Gateway | `localhost:4317`, `localhost:4318`, `localhost:13133` | `otel-gateway:4317` (gRPC), `otel-gateway:4318` (HTTP), `otel-gateway:8888` (self-metrics) | Central OTLP receiver routing to Tempo, Prometheus, and Loki |

## Connecting Per-Stack Collectors (`stravin-obs`)

Join the external `stravin-obs` network from `stravin-dev/core` or `stravin-dev/platform` Compose files:

```yaml
networks:
  stravin-obs:
    external: true
```

Attach your per-stack collector (`core-otel-collector` or `platform-otel-collector`) to `stravin-obs` and export OTLP to the central gateway:

```yaml
exporters:
  otlp/gateway:
    endpoint: otel-gateway:4317
    tls:
      insecure: true
```

## Provisioned Datasources & Cross-Linking

Grafana is pre-provisioned with stable datasource UIDs (`prometheus`, `tempo`, `loki`):

- **Prometheus -> Tempo**: Exemplars (`trace_id`) link directly to Tempo traces.
- **Tempo -> Loki**: `tracesToLogsV2` filters Loki logs by trace ID and `service_name`.
- **Tempo -> Prometheus**: `serviceMap` and `nodeGraph` are backed by Tempo's metrics generator remote-writing to Prometheus.
- **Loki -> Tempo**: Derived fields extract `trace_id` labels and log lines into clickable Tempo trace links.
