FROM python:3.12-slim
RUN pip install --no-cache-dir gspread==6.2.1 google-auth==2.40.3 tzdata==2025.2
COPY saver.py /saver.py
USER 1000
CMD ["python","-u","/saver.py"]
