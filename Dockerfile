FROM pytorch/pytorch:2.7.0-cuda12.8-cudnn9-runtime

RUN pip install --no-cache-dir runpod requests

COPY rp_handler.py /rp_handler.py

CMD ["python", "/rp_handler.py"]
