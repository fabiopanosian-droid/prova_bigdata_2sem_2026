FROM python:3.10-slim-bookworm


RUN apt-get update && \
    apt-get install -y --no-install-recommends openjdk-17-jre-headless procps && \
    rm -rf /var/lib/apt/lists/*


RUN ln -s "$(dirname "$(dirname "$(readlink -f "$(which java)")")")" /opt/java
ENV JAVA_HOME=/opt/java
ENV PATH="${JAVA_HOME}/bin:${PATH}"
ENV PYTHONUNBUFFERED=1


WORKDIR /app
COPY requirements.txt .                              
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

RUN pip install --no-cache-dir -r requirements.txt


COPY . .


RUN sed -i 's/\r$//' run.sh && chmod +x run.sh