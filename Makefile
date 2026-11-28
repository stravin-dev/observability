SHELL := /usr/bin/env bash
COMPOSE := $(shell docker compose version >/dev/null 2>&1 && echo "docker compose" || echo "docker-compose")

.PHONY: up down validate ps logs

up:
	$(COMPOSE) up -d
	@echo "Waiting for observability stack readiness..."
	@for pair in \
		"otel-gateway|http://127.0.0.1:13133/" \
		"prometheus|http://127.0.0.1:9090/-/ready" \
		"tempo|http://127.0.0.1:3200/ready" \
		"loki|http://127.0.0.1:3100/ready" \
		"grafana|http://127.0.0.1:3001/api/health"; do \
		name="$${pair%%|*}"; \
		url="$${pair#*|}"; \
		printf "  waiting for %s (%s)..." "$$name" "$$url"; \
		for i in $$(seq 1 60); do \
			if curl -fsS "$$url" >/dev/null 2>&1; then \
				echo " ready"; \
				break; \
			fi; \
			if [ "$$i" -eq 60 ]; then \
				echo " TIMED OUT"; \
				exit 1; \
			fi; \
			sleep 1; \
		done; \
	done
	@echo "Observability stack ready:"
	@echo "  Grafana:      http://localhost:3001"
	@echo "  Prometheus:   http://localhost:9090"
	@echo "  Tempo:        http://localhost:3200"
	@echo "  Loki:         http://localhost:3100"
	@echo "  OTel Gateway: grpc://localhost:4317 | http://localhost:4318"

down:
	$(COMPOSE) down

ps:
	$(COMPOSE) ps

logs:
	$(COMPOSE) logs -f

validate:
	$(COMPOSE) config -q
	@echo "Validating YAML configs..."
	@if python3 -c "import yaml" >/dev/null 2>&1; then \
		python3 -c 'import glob, yaml; files = sorted(set(glob.glob("*.yml") + glob.glob("*.yaml") + glob.glob("config/*.yml") + glob.glob("config/*.yaml") + glob.glob("grafana/**/*.yml", recursive=True) + glob.glob("grafana/**/*.yaml", recursive=True) + glob.glob(".github/**/*.yml", recursive=True) + glob.glob(".github/**/*.yaml", recursive=True))); [yaml.safe_load(open(f)) for f in files]; print(f"Validated {len(files)} YAML files")'; \
	elif command -v ruby >/dev/null 2>&1; then \
		ruby -ryaml -e 'files = (Dir.glob("*.{yml,yaml}") + Dir.glob("config/*.{yml,yaml}") + Dir.glob("grafana/**/*.{yml,yaml}") + Dir.glob(".github/**/*.{yml,yaml}")).uniq.sort; files.each { |f| YAML.parse(File.read(f)) }; puts "Validated #{files.length} YAML files"'; \
	else \
		echo "ERROR: neither python3+pyyaml nor ruby found for YAML validation" >&2; \
		exit 1; \
	fi
	@echo "Validating dashboard JSON files..."
	@python3 -c 'import glob, json; files = sorted(glob.glob("grafana/provisioning/dashboards/**/*.json", recursive=True)); [json.load(open(f)) for f in files]; print(f"Validated {len(files)} JSON dashboard files")'
