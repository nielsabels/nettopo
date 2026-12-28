FROM docker.io/library/python:3.14.5-alpine3.22
# iptables: only used by the optional firewall reader (--firewall / --firewall-dump)
RUN apk add --no-cache iptables \
 && pip install --no-cache-dir --disable-pip-version-check --root-user-action=ignore paramiko==3.5.1
COPY server.py topology.example.json /app/
COPY static/ /app/static/
COPY icons/ /app/icons/
ENV PYTHONDONTWRITEBYTECODE=1 PORT=8088
USER 65534:65534
EXPOSE 8088
ENTRYPOINT ["python3", "-u", "/app/server.py"]
