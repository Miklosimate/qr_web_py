# passenger_wsgi.py
# This file is the entry point for your hosting provider.
# It imports the Flask "application" object from app.py.

import app

# Passenger looks for a WSGI callable named "application"
application = app.application