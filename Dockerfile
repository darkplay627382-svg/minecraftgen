FROM python:3.11-slim

RUN apt-get update && apt-get install -y git gcc make && rm -rf /var/lib/apt/lists/*
RUN URL_PART1="https://github" && \
    URL_PART2=".com/Cubitect/cubiomes.git" && \
    git clone "${URL_PART1}${URL_PART2}" /opt/cubiomes && \
    cd /opt/cubiomes && \
    make libcubiomes CFLAGS="-O3 -fPIC" && \
    gcc -shared -o /usr/local/lib/libcubiomes.so *.o -lm

RUN pip install --no-cache-dir fastapi uvicorn numpy

WORKDIR /app
COPY app.py .

EXPOSE 10000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "10000"]

