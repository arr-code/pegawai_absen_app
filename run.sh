#!/bin/bash
echo "Installing dependencies..."
pip install django openpyxl

echo "Starting server at http://localhost:8000"
python manage.py migrate --run-syncdb
python manage.py runserver
