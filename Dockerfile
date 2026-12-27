FROM python:3.11-slim

RUN apt-get update && apt-get install -y git gcc make && rm -rf /var/lib/apt/lists/*
RUN git clone https://github.com /opt/cubiomes && \
    cd /opt/cubiomes && \
    make libcubiomes CFLAGS="-O3 -fPIC" && \
    gcc -shared -o /usr/local/lib/libcubiomes.so *.o -lm

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .

EXPOSE 10000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "10000"]
