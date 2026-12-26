FROM python:3.12-slim
WORKDIR /service
COPY requirements.txt /service/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py /service/app.py
EXPOSE 8000
CMD ["gunicorn","--bind","0.0.0.0:8000","app:app"]
