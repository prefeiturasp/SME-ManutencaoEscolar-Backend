CONTAINER = backend
COMPOSE_FILE = docker-compose-dev.yml
DC = docker compose -f $(COMPOSE_FILE)
EXEC = $(DC) exec $(CONTAINER)

.PHONY: help up up-dev up-observabilidade down-observabilidade logs-observabilidade status-observabilidade restart-observabilidade down build build-sem-cache logs restart makemigrations migrate shell create-app test coverage lint format typecheck docs gerar-docs bash terminal clean

help: ## Mostra esta mensagem de ajuda com os comandos disponíveis
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-24s\033[0m %s\n", $$1, $$2}'

# ==========================================
# Comandos do Docker
# ==========================================
up: ## Inicializa todos os serviços, incluindo a stack de observabilidade, em segundo plano
	$(DC) up -d

up-dev: ## Sobe backend, postgres, MinIO e inicialização dos buckets
	$(DC) up backend postgres minio minio-init

up-observabilidade: ## Sobe backend, dependências e toda a stack de observabilidade
	$(DC) up -d backend postgres minio minio-init elasticsearch kibana apm-server rabbitmq logstash

down-observabilidade: ## Para e remove somente os containers de observabilidade, preservando os volumes
	$(DC) stop elasticsearch kibana apm-server rabbitmq logstash
	$(DC) rm -f elasticsearch kibana apm-server rabbitmq logstash

logs-observabilidade: ## Acompanha os logs da stack de observabilidade
	$(DC) logs -f elasticsearch kibana apm-server rabbitmq logstash

status-observabilidade: ## Exibe o status da stack de observabilidade
	$(DC) ps elasticsearch kibana apm-server rabbitmq logstash

restart-observabilidade: ## Reinicia os serviços de observabilidade
	$(DC) restart elasticsearch kibana apm-server rabbitmq logstash

down: ## Para e remove todos os containers, redes e volumes locais (sem apagar volumes nomeados)
	$(DC) down

build: ## Reconstrói as imagens do Docker (necessário após alterar pacotes/requirements)
	$(DC) build

build-sem-cache: ## Reconstrói as imagens do Docker (necessário após alterar pacotes/requirements) sem cache
	$(DC) build --no-cache

logs: ## Visualiza os logs dos containers em tempo real
	$(DC) logs -f

restart: ## Reinicia todos os serviços do ambiente principal
	$(DC) restart

status: ## Exibe o status atual de execução dos serviços do ambiente principal
	$(DC) ps

# ==========================================
# Comandos do Django
# ==========================================
makemigrations: ## Cria novas migrações baseadas nas mudanças dos models
	$(EXEC) python manage.py makemigrations

migrate: ## Aplica as migrações ao banco de dados Postgres
	$(EXEC) python manage.py migrate

shell: ## Abre o shell interativo do Django
	$(EXEC) python manage.py shell

create-app: ## Cria um novo app. Uso: make create-app app=nome_do_app
	@if [ -z "$(app)" ]; then echo "Erro: Informe o nome do app. Ex: make create-app app=core"; exit 1; fi
	bash scripts/criar_novo_app.sh $(app)

# ==========================================
# Testes e Cobertura
# ==========================================
test: ## Roda a suíte de testes com o pytest. Opcional: path=caminho/do/teste
	$(EXEC) pytest $(path)

coverage: ## Roda os testes, gera o relatório de cobertura em HTML na pasta htmlcov/ e abre o relatório no navegador.
	$(EXEC) pytest --cov --cov-report=html && xdg-open htmlcov/index.html

# ==========================================
# Qualidade de Código (Linting/Tipagem)
# ==========================================
lint: ## Verifica problemas no código usando o Ruff
	$(EXEC) ruff check .

format: ## Formata o código automaticamente usando o Black
	$(EXEC) black .

typecheck: ## Verifica a tipagem estática do código usando o MyPy
	$(EXEC) mypy .

# ==========================================
# Documentação (Sphinx)
# ==========================================
docs: ## Gera a documentação do projeto em HTML usando o Sphinx (assume que existe uma pasta 'docs')
	$(EXEC) rm -rf docs/_build/html
	$(EXEC) sphinx-build -b html docs/ docs/_build/html

gerar-docs: ## Gera a documentação com o comado gerar_docs. make gerar-docs app=nome_do_app
	@if [ -z "$(app)" ]; then echo "Erro: Informe o nome do app. Ex: make create-app app=core"; exit 1; fi
	$(EXEC) python manage.py gerar_docs $(app)
	$(EXEC) rm -rf docs/_build/html
	$(EXEC) sphinx-build -b html docs/ docs/_build/html

# ==========================================
# Utilitários
# ==========================================
bash: ## Abre um terminal interativo (Bash) dentro do container backend
	$(EXEC) bash

terminal: ## Alias para o comando bash (Abre o terminal dentro do container)
	$(EXEC) bash

clean: ## Remove arquivos temporários e de cache do projeto
	$(DC) exec -u root $(CONTAINER) find . -type f -name '*.pyc' -delete
	$(DC) exec -u root $(CONTAINER) find . -type d -name '__pycache__' -exec rm -rf {} +
	$(DC) exec -u root $(CONTAINER) find . -type d -name '.pytest_cache' -exec rm -rf {} +
	$(DC) exec -u root $(CONTAINER) find . -type d -name 'htmlcov' -exec rm -rf {} +
	$(DC) exec -u root $(CONTAINER) find . -type d -name '.mypy_cache' -exec rm -rf {} +
	$(DC) exec -u root $(CONTAINER) find . -type d -name '.ruff_cache' -exec rm -rf {} +
	$(DC) exec -u root $(CONTAINER) find . -type f -name '.coverage' -delete
