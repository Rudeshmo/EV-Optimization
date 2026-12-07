.PHONY: install test lint run
install:
	python -m pip install -r requirements-dev.txt

test:
	python -m pytest

lint:
	ruff check app src tests scripts

run:
	streamlit run app/main.py
