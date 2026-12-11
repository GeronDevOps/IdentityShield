FROM python:3.12-slim
WORKDIR /lab
COPY server.py estilos.css ./
ENV PYTHONDONTWRITEBYTECODE=1
USER 65532
CMD ["python", "server.py", "--container"]
