FROM python:3.10-slim
WORKDIR /service
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py ./
COPY configs configs
USER 10001
EXPOSE 8000
CMD ["python", "api_serve_apm.py", "--host", "0.0.0.0"]
