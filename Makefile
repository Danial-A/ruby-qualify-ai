.PHONY: help install validate check-venv qualify clean lint format

# Default target
.DEFAULT_GOAL := help

# Python interpreter
PYTHON := python3
PIP := $(PYTHON) -m pip
VENV := venv
VENV_BIN := $(VENV)/bin
PYTHON_VENV := $(VENV_BIN)/python
PIP_VENV := $(VENV_BIN)/pip

# Colors for output
BLUE := \033[0;34m
GREEN := \033[0;32m
YELLOW := \033[0;33m
RED := \033[0;31m
NC := \033[0m # No Color

help: ## Show this help message
	@echo "$(BLUE)QualifyAI - Lead Qualification System$(NC)"
	@echo "========================================"
	@echo ""
	@echo "$(GREEN)Available targets:$(NC)"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(BLUE)%-15s$(NC) %s\n", $$1, $$2}'
	@echo ""
	@echo "$(GREEN)Quick start:$(NC)"
	@echo "  make qualify                      # Run default scenario (perfect_lead)"
	@echo "  make qualify SCENARIO=stage1_reject  # Run specific scenario"
	@echo "  make qualify LEAD=my_lead.json    # Run custom lead file"
	@echo "  make qualify VERBOSE=1            # Show detailed agent outputs"
	@echo ""
	@echo "Commands:"
	@echo "  make install                      - Set up venv and install dependencies"
	@echo "  make qualify                      - Run qualification (default: perfect_lead)"
	@echo "  make qualify SCENARIO=<name>      - Run specific scenario"
	@echo "  make qualify LEAD=<path>          - Run custom lead file"
	@echo "  make qualify VERBOSE=1            - Show detailed output"
	@echo ""
	@echo "Development:"
	@echo "  make format        - Format code with black"
	@echo "  make lint          - Lint code with pylint"
	@echo "  make clean         - Remove venv and cache files"
	@echo ""
	@echo "Scenarios: perfect_lead, stage1_reject, stage2_reject, stage3_reject, borderline_pass"

install: ## Set up virtual environment and install dependencies
	@if [ ! -d $(VENV) ]; then \
		echo "$(BLUE)Creating virtual environment...$(NC)"; \
		$(PYTHON) -m venv $(VENV); \
		echo "$(GREEN)✓ Virtual environment created$(NC)"; \
	fi
	@echo "$(BLUE)Installing dependencies...$(NC)"
	@$(PIP_VENV) install --upgrade pip
	@$(PIP_VENV) install -r requirements.txt
	@echo "$(GREEN)✓ Dependencies installed$(NC)"

validate: ## Validate Azure OpenAI configuration
	@if [ ! -f .env ]; then \
		echo "$(YELLOW)⚠️  .env file not found$(NC)"; \
		echo "$(BLUE)Creating .env from template...$(NC)"; \
		cp .env.example .env; \
		echo "$(RED)❌ Please configure your Azure OpenAI credentials in .env$(NC)"; \
		exit 1; \
	fi
	@echo "$(BLUE)Validating Azure OpenAI configuration...$(NC)"
	@$(PYTHON_VENV) -c "import os; from dotenv import load_dotenv; load_dotenv(); endpoint = os.getenv('AZURE_OPENAI_ENDPOINT'); api_key = os.getenv('AZURE_OPENAI_API_KEY'); deployment = os.getenv('AZURE_OPENAI_DEPLOYMENT'); errors = []; \
	(errors.append('AZURE_OPENAI_ENDPOINT') if not endpoint or 'your-resource-name' in endpoint else None); \
	(errors.append('AZURE_OPENAI_API_KEY') if not api_key or 'your_azure_openai_api_key' in api_key else None); \
	(errors.append('AZURE_OPENAI_DEPLOYMENT') if not deployment else None); \
	(print('$(RED)❌ Configuration errors:$(NC)') or [print(f'   - {e} not configured') for e in errors] or print('') or print('Please update your .env file with valid credentials') or exit(1)) if errors else print('$(GREEN)✓ Azure OpenAI configuration valid$(NC)');"

check-venv: ## Check if virtual environment exists
	@if [ ! -d $(VENV) ]; then \
		echo "$(RED)❌ Virtual environment not found. Run 'make install' first.$(NC)"; \
		exit 1; \
	fi

qualify: check-venv validate ## Run lead qualification (SCENARIO=name or LEAD=path, VERBOSE=1 for details)
	@echo "$(BLUE)Running QualifyAI qualification...$(NC)"
	@if [ -n "$(LEAD)" ]; then \
		$(PYTHON_VENV) -m src.app --lead-file $(LEAD) $(if $(VERBOSE),--verbose,); \
	elif [ -n "$(SCENARIO)" ]; then \
		$(PYTHON_VENV) -m src.app --scenario $(SCENARIO) $(if $(VERBOSE),--verbose,); \
	else \
		$(PYTHON_VENV) -m src.app --scenario perfect_lead; \
	fi

lint: check-venv ## Run code linting
	@echo "$(BLUE)Running linter...$(NC)"
	@if $(PYTHON_VENV) -c "import pylint" 2>/dev/null; then \
		$(PYTHON_VENV) -m pylint src/ --disable=C0111,R0903 || true; \
		echo "$(GREEN)✓ Linting complete$(NC)"; \
	else \
		echo "$(YELLOW)⚠️  pylint not installed. Install with: $(VENV_BIN)/pip install pylint$(NC)"; \
		exit 1; \
	fi

format: check-venv ## Format code with black
	@echo "$(BLUE)Formatting code...$(NC)"
	@if $(PYTHON_VENV) -c "import black" 2>/dev/null; then \
		$(PYTHON_VENV) -m black src/ tests/ --line-length 100; \
		echo "$(GREEN)✓ Code formatted$(NC)"; \
	else \
		echo "$(YELLOW)⚠️  black not installed. Install with: $(VENV_BIN)/pip install black$(NC)"; \
		exit 1; \
	fi

clean: ## Remove virtual environment and cache files
	@echo "$(BLUE)Cleaning up...$(NC)"
	@rm -rf $(VENV)
	@find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	@find . -type f -name "*.pyc" -delete 2>/dev/null || true
	@echo "$(GREEN)✓ Cleanup complete$(NC)"

