FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
COPY examples ./examples
RUN mkdir -p output

RUN pip install --no-cache-dir -e .

ENTRYPOINT ["inpost-what-if"]
CMD ["--help"]
