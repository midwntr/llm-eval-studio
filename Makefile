.PHONY: test eval demo api clean

test:
	python3 -m unittest discover -s tests -v

eval:
	python3 evals/run_evals.py

demo:
	python3 -m evalstudio.cli demo

api:
	python3 -m evalstudio.cli serve

clean:
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
