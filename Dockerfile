FROM python:3.14-slim-trixie
WORKDIR /app
COPY pyproject.toml ./
COPY src/ src/
COPY schema/ schema/
RUN python -m pip install --no-cache-dir --disable-pip-version-check -e .
ENV PYTHONDONTWRITEBYTECODE=1
USER nobody
ENTRYPOINT ["python", "-m", "octoconv_worker_imagepdf"]
